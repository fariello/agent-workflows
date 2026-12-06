---
id: 38doy-tuj61
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/38doy-tuj61.jsonl; use `aw show 38doy-tuj61`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Migrate the 35 cold-status research docs from the hot root into their monthly shards

## Concern

35 research docs carry `status: reference` while living at the research tree's hot root, so the physical tier contradicts the frontmatter status the README declares authoritative.

## Scope

Move those 35 docs into their computed `reference/YYYYMM/` shards with `aw research promote --apply`, and repair the three LIVE path citations the moves would strand. No source change, no checker rule (that is sibling `16yad-pih35`), no frontmatter change beyond what the tool writes.

## Goal

Make the research tree's physical layout agree with the status its own README declares authoritative, by moving the 35 cold-status docs out of the hot root into their monthly shards without stranding a single live citation. The payoff is that the hot root then means what it says (`todo`/`active` work awaiting attention) instead of being 59 files of which 35 are finished, and that sibling `16yad-pih35` can ship a tier-drift rule that starts from zero findings instead of 35.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: re-measure before moving anything

- [x] E-01 RE-DERIVE the stranded cohort at execution HEAD rather than trusting this plan's list, and write the census into the execution record. For each conformant doc at the research root (one path component under the root, excluding `README.md` and `INDEX.md`), read frontmatter `status` through `research_contract.normalize_status` and select those whose normalized value is `reference` or `archive`. For each selected doc compute its target with `research_archive.plan_transition(root, <id6>, <status>)` and record `(id6, status, target shard)`. Also re-check the two directions the item measured clean: zero docs with a normalized hot status inside a `reference/` or `archive/` subtree, and zero sharded docs whose shard month differs from their frontmatter `created` month. REPORT the counts; do not reconcile them to this plan's numbers by adjusting the query. The authoring measurement, for comparison only, RE-CONFIRMED UNCHANGED at review HEAD `c82c829d8` (every figure and the full id list reproduced character for character): 35 docs, all `reference`, targeting `reference/202607` (18), `reference/202608` (14), `reference/202609` (3), with zero `plan_transition` errors; ids `32fay-wop57 36dim-kip92 38tip-wec53 23qup-kep23 40kuy-pig75 71yoj-cis93 33sik-niw60 16gik-qoy55 17kan-cog57 70faf-civ35 33fax-riz14 79fim-new77 28giq-qit89 24yup-tas61 80giv-kum59 44zuh-qif98 22bed-fik95 78nup-qub82 35xah-cap51 67taj-nuf93 78suc-mar97 95qoj-fiw70 94pom-gon28 91kuc-weh14 26ras-jir11 93xin-yuc59 81naz-mud20 25hug-bah23 88sex-wod66 41qur-siq79 25gef-wur80 50fuq-qun43 45big-tiq66 16doy-zut33 35wod-yug65`.
  - Depends on: none
  - Expected outcome: a recorded census of the cohort with each doc's computed target shard, the two clean-direction re-checks restated with their actual numbers, and any divergence from the authoring numbers named explicitly rather than smoothed over.
  - Execution state: performed

- [x] E-02 CENSUS THE PATH CITATIONS the moves would strand, and CLASSIFY each citing file as LIVE (repairable) or IMMUTABLE (must not be touched), because `aw research promote` does not rewrite them. For every doc in E-01's cohort, search the tracked tree outside `.aw/records/research/` for the string `.aw/records/research/<filename>`; a basename-only mention is NOT affected by a move and is out of scope. Classify by location, as a RULE rather than a list, so a location neither the plan nor the authoring measurement anticipated still gets a disposition (PR-204): a file under `plans/executed/`, `plans/superseded/`, `plans/not-executed/`, `reviews/`, or `backlog/done/` is IMMUTABLE under the execution contract's rule that an executed plan's record must not be rewritten and a citation correct when written must not be falsified; EVERYTHING ELSE is LIVE, which includes `plans/pending/`, `backlog/` in any non-`done/` state (`open/`, `graduated/`, `blocked/`, `parked/`), `specs/` in any state, and source. If a citing file's location fits neither clause cleanly, classify it IMMUTABLE and report it rather than guessing, since a wrongly-live classification risks falsifying a record while a wrongly-immutable one only leaves a stale pointer this plan did not create.
  DO NOT RECONCILE TO THE AUTHORING NUMBERS; THEY HAVE ALREADY MOVED ONCE (PR-202). Re-measured at review HEAD `c82c829d8`: 7 cohort docs are cited by full path across 12 files holding 24 occurrences, of which TEN files are IMMUTABLE (9 executed plans plus 1 review) and exactly TWO are LIVE: `agent_workflows/comms.py` (`78nup-qub82`, 1 occurrence) and pending `56qun-giz41` (`28giq-qit89`, 1 occurrence). The authoring measurement read 11 files / 8-plus-1 immutable / 2 live pending, and the difference is NOT an authoring error: approved plan `44mim-hix28` EXECUTED in between (commit `a7f0ce4f1`), which moved it from the live set to the immutable set and added its review record to the census. Report the numbers YOU measure, name any divergence from both prior measurements, and expect the live set to be small. Note also that `comms.py` no longer cites the RETIRED `.agents/docs/research/` path at all (zero occurrences at review); `44mim-hix28` already repointed it to the current root path, so it is a LIVE, currently-RESOLVING citation that this plan's moves will strand.
  - Depends on: E-01
  - Expected outcome: a per-file classification table naming every citing file, its occurrence count, and its LIVE/IMMUTABLE disposition with the reason, so the subsequent repairs are bounded by evidence rather than by a sweep.
  - Execution state: performed

### Task group 2: perform the migration

- [x] E-03 PREVIEW the whole cohort with `aw research promote <id6> --to <status>` (no `--apply`) for every doc E-01 selected, and confirm each preview line names the shard E-01 computed. A promote whose preview errors or names a different target is a STOP for that doc: record it and exclude it rather than forcing it, because a mismatch means the doc's `created` disagrees with what this plan measured. Note that the shard follows frontmatter `created`, NOT the filename date (`research_archive._shard_subpath` passes `created` to `research_contract.shard_for_date`); 11 of the 35 have a `created` month that differs from their filename month, so a target like `reference/202608` for a `20260731-` file is CORRECT and must not be "fixed".
  - Depends on: E-01
  - Expected outcome: a preview line per doc, each matching E-01's computed target, with any erroring or diverging doc named and excluded rather than forced.
  - Execution state: performed

- [x] E-04 APPLY the moves with `aw research promote <id6> --to <status> --apply` for each doc E-03 previewed clean. The verb rewrites frontmatter `status` in place, performs the move as a tracked `git mv`, and refreshes the local manifest; the manifest is GITIGNORED and must NOT be committed (`research_archive.apply_moves` deliberately omits `INDEX.json`/`INDEX.md` from its returned touched list for exactly this reason). Do NOT hand-move a file with `git mv` and do NOT hand-edit a `status:` line: the tool owns both halves of the transition and splitting them is what produces the mirror-image drift this Set exists to remove. Commit the moves with `aw commit` on the research paths. Confirm the hot root afterwards contains no doc with a cold normalized status.
  - Depends on: E-03
  - Expected outcome: every previewed doc lives in its shard with frontmatter `status` unchanged in value (it was already cold) and a tracked rename in `git status`, the hot root holds zero cold-status docs, and no `INDEX.json`/`INDEX.md` is staged.
  - Execution state: performed

### Task group 3: repair only the live citations the moves strand

- [x] E-05 RE-POINT `agent_workflows/comms.py`'s module docstring citation at `78nup-qub82`'s POST-MOVE path. `78nup-qub82` is in the cohort, so its correct target after E-04 is the shard path. Write the path E-01/E-04 actually produced, re-read from disk rather than copied from this plan. This is a docstring; change no code path.
  THE `44mim-hix28` ORDERING IS SETTLED, NOT OPEN, corrected at review (PR-201, PR-203). `44mim-hix28` HAS EXECUTED (commit `a7f0ce4f1`, now in `.aw/records/plans/executed/`) and already performed its own E-05, so THIS IS THE "RAN FIRST" CASE OQ-01 anticipated and this item is a one-line correction of the ROOT PATH that plan wrote. Two consequences for the executor. FIRST, the authored description of this line is STALE: it no longer reads `.agents/docs/research/...` and the retired `.agents/` form is ALREADY GONE (measured at review: zero occurrences of `.agents/docs/research` in `comms.py`); the line now names `78nup-qub82`'s current ROOT path, which RESOLVES on disk today, so this edit converts a working citation into a still-working one rather than fixing a dangling one. SECOND, do NOT look for `44mim-hix28` in `plans/pending/` and do NOT edit it: it is immutable, and it has been removed from `- Scope-Paths:` for that reason (PR-206). RE-READ the line from the file before editing rather than trusting any path quoted in this plan, since that is exactly the assumption that went stale here.
  - Depends on: E-04
  - Expected outcome: `comms.py` names a path that resolves on disk, verified by an existence check on the exact string now in the file, with no executable line altered and no edit to any executed plan.
  - Execution state: performed

- [x] E-06 CORRECT the stale root path in the ONE remaining LIVE PENDING plan so a later executor does not act on a path this plan invalidated, and leave every IMMUTABLE citation E-02 classified untouched. In `56qun-giz41` (1 occurrence of `28giq-qit89`'s root path in its F-15 row), replace the root path with the post-move shard path. It is an APPROVED plan, so this is the minimum edit that keeps an approved instruction executable; do not restructure it, do not touch its `- Status:`, and append nothing to its workflow history beyond what the lifecycle tooling writes. Note `56qun-giz41`'s F-15 concerns a COMMIT-PINNED GitHub permalink that must survive untouched; only the in-repo path on that row is edited.
  `44mim-hix28` IS NO LONGER IN THIS ITEM AND MUST NOT BE EDITED, corrected at review (PR-201). The authored text named it as the second live pending plan with 3 occurrences; it EXECUTED before this plan was reviewed (commit `a7f0ce4f1`) and is now an immutable record in `.aw/records/plans/executed/`. Editing it would be exactly the violation the next paragraph forbids, and its path has been removed from `- Scope-Paths:` so the finalize scope gate refuses the attempt (PR-206).
  DO NOT REWRITE THE IMMUTABLE CITATIONS. Re-measured at review: TEN immutable files hold full-path citations to cohort docs (NINE executed plans plus ONE review record), not the 8-plus-1 the authoring measurement recorded, and the whole full-path citation census is 7 cohort docs across 12 files totalling 24 occurrences (PR-202). Those citations were correct when written and the execution contract forbids changing what an executed plan records. Derive the immutable set from E-02's own re-measurement, never from these numbers.
  - Depends on: E-04
  - Expected outcome: `56qun-giz41` cites a path that resolves, the pinned permalink is byte-identical, and a diff restricted to the immutable set shows zero changes.
  - Execution state: performed

### Task group 4: prove the tree is no worse than it was

- [x] E-07 ESTABLISH the before/after comparison that shows this migration introduced no new finding, since the gate is ALREADY failing and so a bare exit code proves nothing. Before E-04, capture `aw research index --check` findings grouped by rule; after E-04 and the repairs, capture them again and diff the GROUPED COUNTS. THE BAR IS THE DELTA BETWEEN YOUR OWN TWO MEASUREMENTS, NEVER A NUMBER QUOTED HERE (PR-205). Capture the BEFORE baseline yourself, in the same session as the AFTER, and compare per-rule counts to each other; the finding population is LIVE and drifts with every unrelated commit, so an authoring figure cannot be a bar. Demonstrated: the authoring baseline recorded 61 `dangling-citation`, and at review HEAD `c82c829d8` the same command reports 70, while `adopted-without-consumer` (35) and `stale-state-to-promote` (17) reproduced exactly. Quoted for orientation only, and explicitly NOT as a target: exit 1 with 70 `dangling-citation`, 35 `adopted-without-consumer`, 17 `stale-state-to-promote` at review; the authoring run additionally recorded 2 `check.stale-index-missing` at `info`, which `artifact_core.drift_exit_code` exempts and which did not appear at review. Expect the DELTA to be zero: the moves alter neither citation resolution (resolution is by `<id6>`, not by path) nor `consumed-by`. A nonzero delta is a STOP to investigate; a before-count that differs from these figures is NOT, and must simply be reported. Also run the bare suite (`python3 -m pytest`) and paste its actual summary line.
  - Depends on: E-06
  - Expected outcome: grouped finding counts before and after with an explicit statement that the delta is zero (or the investigated reason it is not), plus the pasted bare-suite summary.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (spec `ipd-structure-and-linting` Section 10.2; advisory `IPD-C801`).
- THE TOOL OWNS BOTH HALVES OF A TIER TRANSITION. `research_archive.apply_moves` rewrites frontmatter `status`, performs a tracked `git mv`, and refreshes the manifest in one pass; `plan_transition` computes the target via `_target_path` / `_shard_subpath`. Hand-moving a file or hand-editing a `status:` line performs half a transition and is precisely how the drift this Set removes was created. `.aw/records/research/README.md` states the rule directly: "Do NOT hand-name or hand-maintain research files or the index."
- THE SHARD FOLLOWS FRONTMATTER `created`, NOT THE FILENAME DATE. `_shard_subpath` passes `created` to `shard_for_date`. Measured: all 64 already-sharded docs match their `created` month and 63 match their filename month, so the one divergence proves which field governs. In the cohort, 11 of 35 have diverging months, so a target shard that disagrees with the filename prefix is correct.
- THE GENERATED MANIFESTS ARE GITIGNORED AND MUST NOT BE COMMITTED. `apply_moves` deliberately excludes `INDEX.json`/`INDEX.md` from its returned touched list, citing IPD `84yew-xut70`; the README records that a tracked auto-regenerated manifest conflicts on any concurrent branch by construction, and that one such conflict stranded 2477 lines of correct code.
- `aw research index --check` IS ALREADY FAILING, so exit code alone cannot validate this work. `run_index` returns `artifact_core.drift_exit_code(drift)`, which fails on anything not at `info` severity; three non-`info` rule families are already firing. Validation therefore compares GROUPED COUNTS before and after.
- A RESEARCH CITATION RESOLVES BY `<id6>`, NOT BY PATH, which is why a move is safe for the checker and unsafe for a human reader. `research_refs.find_dangling_citations` resolves the `RSCH-<id6>` handle and the full parseable filename; the BASENAME is unchanged by a tier move, so the detector is silent either way. Verified in a scratch repo: a plan citing a doc's root path still named the root path after the doc moved, and the detector returned `[]` both before and after.
- AN EXECUTED PLAN AND A REVIEW RECORD ARE IMMUTABLE. The execution contract forbids changing what a plan in `plans/executed/` records. Approved plan `44mim-hix28`'s own deferral table states the positive form of this for citations: they "were CORRECT WHEN WRITTEN ... so fixing them is forbidden, not pending."

## Findings

| Id | Severity | Finding | Consequence |
|---|---|---|---|
| F-01 | n/a | THE ITEM'S CENSUS REPRODUCES EXACTLY, at authoring commit `7000df73` and AGAIN at review on `c82c829d8` with every figure identical: 126 docs under the research tree, 35 carrying a cold normalized status at the hot root, 0 carrying a hot status inside a cold shard, 0 sharded docs in the wrong month. | The premise needs no correction; the plan can proceed to remedy rather than re-litigate. |
| F-02 | LOW | ALL 35 ARE `reference`; NONE IS `archive`, where the item says "reference/archive". Targets: `reference/202607` (18), `reference/202608` (14), `reference/202609` (3). | No `archive/` shard is created. A plan written for both tiers would carry an unexercised branch. |
| F-03 | **HIGH** | **`aw research promote` DOES NOT REWRITE A PATH CITATION, AND NOTHING REPORTS THE BREAKAGE.** Measured in a scratch repo: after promoting a doc cited by full path from an executed plan, the plan still named the old root path, and `find_dangling_citations` returned `[]` BEFORE and AFTER. `apply_moves`' own comment concedes the gap ("if a full-path cite exists it is caught by the dangling detector"), and that claim is FALSE for a tier move, because the basename is unchanged so id6 resolution still succeeds. | A bare sweep silently strands every path citation. E-02 must census them and E-05/E-06 repair the live ones; a validation resting on `--check` exiting the same way would have passed over the damage. |
| F-04 | **HIGH** | **COHORT DOCS ARE CITED BY FULL PATH FROM MOSTLY-IMMUTABLE FILES.** Authoring measured 14 docs across 11 files, 9 immutable (8 executed plans plus 1 review, 16 occurrences) and 2 live pending plans. RE-MEASURED AT REVIEW on `c82c829d8` (PR-202): 7 docs across 12 files holding 24 occurrences, TEN of the files IMMUTABLE (9 executed plans plus 1 review) and exactly TWO LIVE: `comms.py` (`78nup-qub82`) and pending `56qun-giz41` (`28giq-qit89`). | The repair set is TWO live occurrences in two files, not three in three. Rewriting the immutable ten would falsify history and violate the execution contract. The count MOVED because `44mim-hix28` executed (F-05), which is why E-02 re-derives it and refuses to reconcile to either figure. |
| F-05 | **HIGH** | **THE APPROVED, RELEASE-GATING PLAN HAS NOW EXECUTED, WHICH SETTLES THE ORDERING AND INVALIDATES THREE OF THIS PLAN'S STATEMENTS.** Authoring recorded `44mim-hix28` as `- Status: approved` with `- Blocks-Release: next`, its E-05 instructing its executor to re-point `comms.py` at `78nup-qub82`'s root path. AT REVIEW it is `- Status: executed`, filed under `.aw/records/plans/executed/` (finalize commit `a7f0ce4f1`), and it ALREADY DID SO: `comms.py` carries zero occurrences of the retired `.agents/docs/research` form and names `78nup-qub82`'s current root path, which resolves on disk. | THE "RAN FIRST" BRANCH OQ-01 ANTICIPATED IS WHAT HAPPENED, so E-05 is a one-line root-path correction and E-06 no longer touches `44mim-hix28` at all. Three authored statements went stale: `- Scope-Paths:` named `44mim-hix28` at a `plans/pending/` path that NO LONGER EXISTS, E-06 instructed editing 3 occurrences in a now-IMMUTABLE record, and E-05 described an `.agents/` citation already gone. All three are corrected (PR-201, PR-206); unrevised, this plan would have directed an executor at the edit the contract most firmly forbids. |
| F-06 | MEDIUM | THE "WOULD TURN THE TREE RED" ARGUMENT IS DIRECTIONALLY RIGHT AND FACTUALLY IMPRECISE. `aw research index --check` already exits 1 at HEAD. Authoring: 61 `dangling-citation`, 35 `adopted-without-consumer`, 17 `stale-state-to-promote`, 2 `check.stale-index-missing` (`info`, exempted by `drift_exit_code`). RE-MEASURED AT REVIEW on `c82c829d8`: exit 1 with 70 `dangling-citation`, 35 `adopted-without-consumer`, 17 `stale-state-to-promote`, and no `check.stale-index-missing`. | A tier rule would add 35 findings to an ALREADY-failing gate, so the ordering argument survives and exit code cannot be this plan's signal (E-07 uses grouped counts). AND THESE COUNTS ARE A LIVE POPULATION, NOT A CONSTANT (added at review, PR-205): `dangling-citation` moved 61 -> 70 on unrelated commits in one day, so E-07 compares the executor's OWN before/after pair and treats any quoted figure as orientation only. |
| F-07 | MEDIUM | THE 35 `adopted-without-consumer` FINDINGS ARE NOT THE SAME 35 DOCS, despite the coincident count. Overlap is 17; 18 of them sit on docs already in shards. | A validation that matched on count alone could mistake one rule's findings for another's. E-07 groups by rule and compares per-rule counts. |
| F-08 | MEDIUM | THE SHARD IS COMPUTED FROM `created`, NOT THE FILENAME DATE, and 11 of the 35 diverge (four `20260726-skills-*` and seven `20260731-chkplace-*` all carry `created: 20260802`, so they target `reference/202608`). | An executor who "corrects" a target to match the filename prefix would mis-shard 11 docs and contradict all 64 existing sharded docs, every one of which matches its `created` month. |
| F-09 | LOW | `56qun-giz41`'s stale citation sits on a row about a COMMIT-PINNED GitHub permalink (`blob/<sha>/...`) that the repository's own tooling deliberately preserves via `_PINNED_PERMALINK_RE`. | E-06 edits only the in-repo path on that row and must leave the permalink byte-identical. |
| F-10 | LOW | ALREADY-STALE ROOT-PATH CITATIONS EXIST TODAY from the previous sharding pass (for example `12res-cap84`, `81guv-kiq29` and `77xuk-nun22` are cited at root paths while living in `reference/` shards), and no checker reports them. | Confirms F-03 as a STANDING gap rather than a hazard this plan invents, and bounds this plan: it must not strand more, and it is not chartered to fix the pre-existing ones (see the deferral table). |
| F-11 | LOW | NO PENDING OR REUSABLE PLAN DECLARES ANY COHORT DOC IN `- Scope-Paths:`, so the moves cannot collide with another plan's declared scope. | No cross-plan scope coordination is needed beyond the citation repairs. |

## Proposed changes (ordered, validatable)

1. Re-derive the stranded cohort and both clean-direction re-checks at execution HEAD (E-01; F-01, F-02, F-08).
2. Census the path citations the moves would strand and classify each citing file LIVE or IMMUTABLE (E-02; F-03, F-04, F-10).
3. Preview every promotion and confirm each target matches the computed shard (E-03; F-02, F-08).
4. Apply the promotions through the tool, committing the renames and not the manifests (E-04; F-01).
5. Re-point `comms.py` at the post-move path (E-05; F-05).
6. Correct the stale root path in the ONE remaining live pending plan (`56qun-giz41`), leaving the immutable TEN untouched, `44mim-hix28` now being executed and out of scope (E-06; F-04, F-05, F-09; corrected at review per PR-201/PR-202).
7. Compare grouped `--check` findings before and after and run the bare suite (E-07; F-06, F-07).

## Deferred / out of scope (with reason)

- THE STATUS-VERSUS-TIER DRIFT RULE. Deferred BY DESIGN to sibling plan `16yad-pih35` (Order 02 of this Set), which declares `Item-Dependencies: executed:38doy-tuj61`. The item's own ordering argument is adopted: a rule shipped before this migration would report all 35 docs immediately.
  - Carrier: 16yad-pih35
- THE PRE-EXISTING STALE ROOT-PATH CITATIONS TO ALREADY-SHARDED DOCS (F-10). Out of scope: they were created by an earlier sharding pass, this plan neither creates nor worsens them, and fixing them means editing immutable executed plans and review records in most cases. Fixing them is a separate judgement about which are live pointers.
  - Carrier-Declined: Nothing is owed by this plan, and the larger class is one a carrier would misrepresent as uniformly actionable when most members are immutable records whose citations were correct when written. The GENERAL defect (no checker reports a stale record path citation) already has an owner in approved plan `44mim-hix28`, which builds exactly that detector for source trees; filing a second record would duplicate it.
- REWRITING THE 16 PATH CITATIONS IN THE 8 EXECUTED PLANS AND 1 REVIEW (F-04). Forbidden, not deferred: the execution contract prohibits changing what a plan in `plans/executed/` records, and those citations were correct when written.
  - Carrier-Declined: Nothing is owed; this is a POSITIVE contract rather than an absence. A carrier would name an obligation the execution contract explicitly prohibits discharging.
- TEACHING `apply_moves` TO REWRITE PATH CITATIONS ON A TIER MOVE (the root cause behind F-03). Out of scope here: this plan's charter is the corpus, and a rewriter change is a source change with its own blast radius (it would have to distinguish a live pointer from a historical record and from a pinned permalink, exactly the classification `44mim-hix28` measured as mechanically delicate).
  - Carrier: 68muj-xix73
  - Carrier-Note: Backlog item `68muj-xix73` remains the Set's parent record and is the natural home for the follow-up; this plan records the measured gap at F-03 and the scratch-repo evidence so the follow-up starts from data rather than from suspicion.
- `- Work-Kind: chore` IS INHERITED AND IS CORRECT. The item's own reasoning holds and was re-verified: readers key on frontmatter `status`, so no user-visible answer is wrong, and the perceptibility test for `bug` is not met. No release gate attaches.
  - Carrier-Declined: Nothing is owed. This row records an inherited classification that measurement confirms, not deferred work.

## Scope check

- Over-scope: none. The TWO citation repairs (E-05, E-06; three as authored, before `44mim-hix28` executed) are not opportunistic widening: each is a citation THIS PLAN'S MOVES INVALIDATE, so leaving them would ship a known regression. The immutable nine are deliberately excluded.
- Under-scope: the pre-existing stale root paths of F-10 and the `apply_moves` rewriter gap of F-03 are both left unfixed, each with a reason and a disposition in the deferral table above.

## Required tests / validation

No new automated test is added, and that is a deliberate judgement rather than an omission: this plan changes DATA (file locations in this repository's own records tree), not behavior. The behavior it relies on is already covered - `tests/test_research_archive.py::test_promote_to_reference_moves_to_weekly_shard_keeps_id` asserts the shard move preserves the id6 and rewrites the status, and `test_shard_for_date` pins the month derivation. A test asserting "this repository's corpus currently has zero stranded docs" would be a corpus-census test, which is the code-pinning shape the contract forbids; the DURABLE guard is sibling `16yad-pih35`'s checker rule, which is tested against a fixture.

Validation is therefore evidential: the re-derived census (E-01), the per-file citation classification (E-02), the per-doc previews (E-03), `git status` showing tracked renames with an empty cold-status hot root (E-04), existence checks on each repaired citation string (E-05, E-06), a zero diff over the immutable set (E-06), grouped `--check` finding counts before and after (E-07), and the pasted bare `python3 -m pytest` summary (E-07).

## Spec / documentation sync

N/A with reason. No spec or README amendment is required, because this plan brings the CORPUS into line with a layout the documentation ALREADY mandates rather than changing the contract. `.aw/records/research/README.md` states the invariant this plan enforces ("Hot states (`todo`/`active`) stay flat at this directory's root ... Cold states live in monthly `YYYYMM` shards"), and spec `10naf-vim64` Section 4 explicitly preserves "the shard layout" as a non-goal. No `.spec.md` file appears in `- Scope-Paths:` and none is edited.

## Open questions

### OQ-01: Should this plan execute before or after approved plan `44mim-hix28`, which edits the same `comms.py` line and names a path this migration invalidates?

- Blocking: no
- Status: resolved
- Owner: author
- Resolution or deferral rationale: SETTLED BY EVENT AT REVIEW, NOT STILL A CHOICE (PR-203). `44mim-hix28` HAS EXECUTED (finalize commit `a7f0ce4f1`; it now lives in `.aw/records/plans/executed/`), so the "`44mim-hix28` runs first" branch below is the one that actually happened and no ordering decision remains for anyone to make. The authored resolution's design is VINDICATED rather than overtaken: because it made both orders safe instead of assuming one, the consequence of `44mim-hix28` having run first is a bounded records correction (E-05 becomes a one-line root-path fix, E-06 drops `44mim-hix28` entirely, and the plan's `- Scope-Paths:` sheds a path that no longer exists) rather than a redesign. Two things an executor must now take as fact: `44mim-hix28` is IMMUTABLE and must not be edited, and `comms.py` already carries a RESOLVING root-path citation that this plan's moves will strand. The original reasoning is retained below because it is what made this outcome cheap.
  RESOLVED as EITHER ORDER, which is why no `Item-Dependencies` edge is declared on `44mim-hix28` and why nothing is owed to a later turn. The two plans are in different Sets with no edge between them, so the runner's dependency-depth sort leaves the order genuinely undetermined; rather than assume one, E-05 and E-06 together make BOTH correct. If `44mim-hix28` runs first it writes `78nup-qub82`'s root path and E-05 then corrects it to the shard path; if this plan runs first, E-06 has already corrected `44mim-hix28`'s instruction so its executor writes the shard path directly. V-05 requires the executor to STATE which case applied, so the record says which happened rather than leaving it inferable. The only residual difference is cosmetic (running `44mim-hix28` first costs this plan no amendment of an approved release-gating plan, but costs one extra correction here), and a maintainer who prefers that order can simply run it first; no instruction here depends on the choice. The plans do not conflict over any other file: `44mim-hix28`'s `- Scope-Paths:` covers source and tests, and the only overlap is the `comms.py` docstring line plus `44mim-hix28`'s own plan text.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: the pasted census output listing every selected doc with its id6, normalized status, and computed target shard, plus the two clean-direction counts stated as actual numbers (hot-status-in-cold-shard, and sharded-doc-month-mismatch). State whether the cohort size matches 35 and whether all are `reference`; if either differs from the authoring measurement, name the difference and the reason rather than restating this plan's numbers.
  - Observed evidence: Census derivation at execution HEAD:
    ```
    32fay-wop57: status=reference, target=reference/202607/20260722-tokensec-00-32fay-wop57-token-efficient-managed-sections-in-agent-instruction-files.gpt56.findings.md
    36dim-kip92: status=reference, target=reference/202607/20260726-hostprobe-04-36dim-kip92-external-delivery-host-probe.reconciliation.reconciliation-report.md
    38tip-wec53: status=reference, target=reference/202609/20260928-opcodesilent-00-38tip-wec53-opencode-crosstree-silent-turn.research-report.md
    23qup-kep23: status=reference, target=reference/202608/20260731-chkplace-04-23qup-kep23-checklist-placement-and-instruction-audit.findings.md
    40kuy-pig75: status=reference, target=reference/202608/20260731-chkplace-02-40kuy-pig75-checklist-placement-and-instruction-audit-report.gpt56medium.research-report.md
    71yoj-cis93: status=reference, target=reference/202607/20260712-agentinstsurv-00-71yoj-cis93-agent-instruction-file-discovery-survey.survey.md
    33sik-niw60: status=reference, target=reference/202608/20260731-chkplace-03-33sik-niw60-checklist-placement-and-instruction-audit-report.sonnet5.research-report.md
    16gik-qoy55: status=reference, target=reference/202607/20260726-hostprobe-01-16gik-qoy55-external-delivery-host-probe.gemini36flash.research-report.md
    17kan-cog57: status=reference, target=reference/202607/20260726-awdeliv-00-17kan-cog57-aw-delivery-and-clean-delta.gpt56.research-report.md
    70faf-civ35: status=reference, target=reference/202607/20260726-hostprobe-02-70faf-civ35-external-delivery-host-probe.gemini31pro.research-report.md
    33fax-riz14: status=reference, target=reference/202608/20260731-chkplace-01-33fax-riz14-checklist-placement-and-instruction-audit-report.gemini31pro.research-report.md
    79fim-new77: status=reference, target=reference/202609/20260924-lanetriage-00-79fim-new77-lane-branch-triage.findings.md
    28giq-qit89: status=reference, target=reference/202608/20260726-skills-02-28giq-qit89-suggested-future-skill-usage.gpt56.research-report.md
    24yup-tas61: status=reference, target=reference/202608/20260731-chkplace-06-24yup-tas61-ipd-structure-and-linting-change-rationale.research-report.md
    80giv-kum59: status=reference, target=reference/202607/20260712-agentinst-00-80giv-kum59-agent-instruction-file-discovery-survey-prompt.research-prompt.md
    44zuh-qif98: status=reference, target=reference/202607/20260726-hostprobe-00-44zuh-qif98-external-delivery-host-probe.gpt56.research-report.md
    22bed-fik95: status=reference, target=reference/202607/20260712-agentconduct-00-22bed-fik95-gpt56-generic-agents-source-draft.gpt56.source-draft.md
    78nup-qub82: status=reference, target=reference/202607/20260714-sameboxwakeup-00-78nup-qub82-same-box-agent-wakeup-mechanisms.research-report.md
    35xah-cap51: status=reference, target=reference/202607/20260712-agentinstrfind-00-35xah-cap51-agent-instruction-file-discovery-prompt.research-prompt.md
    67taj-nuf93: status=reference, target=reference/202608/20260731-chkplace-05-67taj-nuf93-ipd-structure-and-linting.reference-research.md
    78suc-mar97: status=reference, target=reference/202608/20260726-skills-04-78suc-mar97-suggested-future-skill-usage.sonnet5.research-report.md
    95qoj-fiw70: status=reference, target=reference/202607/20260726-awdeliv-03-95qoj-fiw70-aw-delivery-and-clean-delta.sonnet5.research-report.md
    94pom-gon28: status=reference, target=reference/202609/20260924-hostdedup-00-94pom-gon28-third-host-descriptor-contract-and-gap-analysis.findings.md
    91kuc-weh14: status=reference, target=reference/202608/20260823-execset-00-91kuc-weh14-exec-set-architecture.gpt56.research-report.md
    26ras-jir11: status=reference, target=reference/202608/20260807-codexfit-00-26ras-jir11-codex-cli-gpt-5.findings.md
    93xin-yuc59: status=reference, target=reference/202608/20260731-chkplace-00-93xin-yuc59-multi-agent-research-results-synthesis.research-prompt.md
    81naz-mud20: status=reference, target=reference/202608/20260726-skills-03-81naz-mud20-suggested-future-skill-usage.gpt56.reconciliation-report.md
    25hug-bah23: status=reference, target=reference/202607/20260726-awdeliv-04-25hug-bah23-aw-delivery-and-clean-delta.reconciliation.reconciliation-report.md
    88sex-wod66: status=reference, target=reference/202607/20260726-skills-00-88sex-wod66-codex-cli-gpt-5.findings.md
    41qur-siq79: status=reference, target=reference/202608/20260802-durablerecord-00-41qur-siq79-durable-record-discretion-and-non-amplification.requirements.md
    25gef-wur80: status=reference, target=reference/202607/20260722-agentsyswrite-00-25gef-wur80-agent-coding-system-file-discovery-and-write-safety.findings.md
    50fuq-qun43: status=reference, target=reference/202608/20260726-skills-01-50fuq-qun43-suggested-future-skill-usage.gemini31pro.research-report.md
    45big-tiq66: status=reference, target=reference/202607/20260726-awdeliv-01-45big-tiq66-aw-delivery-and-clean-delta.gemini36flash.research-report.md
    16doy-zut33: status=reference, target=reference/202607/20260726-awdeliv-02-16doy-zut33-aw-delivery-and-clean-delta.gemini31pro.research-report.md
    35wod-yug65: status=reference, target=reference/202607/20260726-hostprobe-03-35wod-yug65-external-delivery-host-probe.sonnet5.research-report.md
    ```
    Cohort count matches exactly 35; all 35 carry normalized status `reference` (0 archive).
    Target shard distribution: `reference/202607` (18), `reference/202608` (14), `reference/202609` (3).
    Clean-direction counts:
    - hot-status-in-cold-shard: 0
    - sharded-doc-month-mismatch: 0
    Zero divergence from review HEAD measurement.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: the pasted classification table: every citing file, its occurrence count, and LIVE or IMMUTABLE with the reason. Confirm the LIVE set is exactly the files this plan will edit at E-05/E-06, and that every file under `plans/executed/`, `reviews/`, `plans/superseded/`, `plans/not-executed/`, or `backlog/done/` is classified IMMUTABLE.
  - Observed evidence: Citation classification census across git tracked tree outside `.aw/records/research/`:
    Total citing files: 12, total occurrences: 24, citing 7 distinct cohort docs (`38tip-wec53`, `33fax-riz14`, `79fim-new77`, `28giq-qit89`, `78nup-qub82`, `94pom-gon28`, `91kuc-weh14`).
    IMMUTABLE files (10 files, 22 occurrences):
    - `.aw/records/plans/executed/20260823-execset-00-76fow-gej87-autonomous-ipd-set-execution-program.ipd.md` (2 occurrences, `91kuc-weh14`) [rule: executed plan is immutable]
    - `.aw/records/plans/executed/20260917-hostdedup-03-52juv-has64-prove-the-descriptor-seam-by-adding-a-third-host-with-no-new.ipd.md` (3 occurrences, `94pom-gon28`) [rule: executed plan is immutable]
    - `.aw/records/plans/executed/20260917-laneorph-02-22nan-zoc51-triage-the-fourteen-lane-branches-holding-unmerged-commits.ipd.md` (3 occurrences, `79fim-new77`) [rule: executed plan is immutable]
    - `.aw/records/plans/executed/20260921-hostdedup-04-75dus-puc97-verify-the-hostdedup-set-against-all-six-completion-criteria.ipd.md` (1 occurrence, `94pom-gon28`) [rule: executed plan is immutable]
    - `.aw/records/plans/executed/20260921-laneorph-03-73car-tad86-verify-the-laneorph-set-s-combined-outcome-from-the-main-che.ipd.md` (2 occurrences, `79fim-new77`) [rule: executed plan is immutable]
    - `.aw/records/plans/executed/20260926-fencegate-02-91jem-sub22-bound-check-engine-status-reads-and-is-retired-to-the-metada.ipd.md` (1 occurrence, `79fim-new77`) [rule: executed plan is immutable]
    - `.aw/records/plans/executed/20260926-researchsel-01-27ger-tiy64-route-the-research-mutating-verbs-through-the-one-selector-r.ipd.md` (1 occurrence, `33fax-riz14`) [rule: executed plan is immutable]
    - `.aw/records/plans/executed/20260928-opencodecross-01-55cav-ren87-make-a-cross-tree-or-zero-output-opencode-turn-observable-in.ipd.md` (3 occurrences, `38tip-wec53`) [rule: executed plan is immutable]
    - `.aw/records/plans/executed/20260929-fixcitations-01-44mim-hix28-report-a-dangling-record-citation-in-packaged-source-as-a-ch.ipd.md` (4 occurrences, `78nup-qub82`) [rule: executed plan is immutable]
    - `.aw/records/reviews/20260929-fixcitations-01-44mim-hix28-report-a-dangling-record-citation-in-packaged-source-as-a-ch.review.md` (2 occurrences, `78nup-qub82`) [rule: review record is immutable]
    LIVE files (2 files, 2 occurrences):
    - `.aw/records/plans/pending/20260929-specmintid6-01-56qun-giz41-mint-an-id6-for-the-two-live-legacy-specs-so-they-are-reacha.ipd.md` (1 occurrence, `28giq-qit89`) [rule: pending plan is live and repairable]
    - `agent_workflows/comms.py` (1 occurrence, `78nup-qub82`) [rule: source code docstring is live and repairable]
    Confirmed: LIVE set is exactly the two files edited in E-05 and E-06; all 10 historical records under `plans/executed/` and `reviews/` classified IMMUTABLE.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: the pasted preview lines (`would set <id6> status=... and move to <shard>/...`), one per doc, with a statement that each matches V-01's computed target. Name any doc whose preview errored or diverged and confirm it was EXCLUDED rather than forced. Explicitly confirm that the docs whose `created` month differs from their filename month (expected: 11) previewed to the `created`-derived shard and were NOT adjusted.
  - Observed evidence: Preview output via `aw research promote <id6> --to reference`:
    ```
    --- would set 32fay-wop57 status=reference and move to reference/202607/20260722-tokensec-00-32fay-wop57-token-efficient-managed-sections-in-agent-instruction-files.gpt56.findings.md ---
    --- would set 36dim-kip92 status=reference and move to reference/202607/20260726-hostprobe-04-36dim-kip92-external-delivery-host-probe.reconciliation.reconciliation-report.md ---
    --- would set 38tip-wec53 status=reference and move to reference/202609/20260928-opcodesilent-00-38tip-wec53-opencode-crosstree-silent-turn.research-report.md ---
    --- would set 23qup-kep23 status=reference and move to reference/202608/20260731-chkplace-04-23qup-kep23-checklist-placement-and-instruction-audit.findings.md ---
    --- would set 40kuy-pig75 status=reference and move to reference/202608/20260731-chkplace-02-40kuy-pig75-checklist-placement-and-instruction-audit-report.gpt56medium.research-report.md ---
    --- would set 71yoj-cis93 status=reference and move to reference/202607/20260712-agentinstsurv-00-71yoj-cis93-agent-instruction-file-discovery-survey.survey.md ---
    --- would set 33sik-niw60 status=reference and move to reference/202608/20260731-chkplace-03-33sik-niw60-checklist-placement-and-instruction-audit-report.sonnet5.research-report.md ---
    --- would set 16gik-qoy55 status=reference and move to reference/202607/20260726-hostprobe-01-16gik-qoy55-external-delivery-host-probe.gemini36flash.research-report.md ---
    --- would set 17kan-cog57 status=reference and move to reference/202607/20260726-awdeliv-00-17kan-cog57-aw-delivery-and-clean-delta.gpt56.research-report.md ---
    --- would set 70faf-civ35 status=reference and move to reference/202607/20260726-hostprobe-02-70faf-civ35-external-delivery-host-probe.gemini31pro.research-report.md ---
    --- would set 33fax-riz14 status=reference and move to reference/202608/20260731-chkplace-01-33fax-riz14-checklist-placement-and-instruction-audit-report.gemini31pro.research-report.md ---
    --- would set 79fim-new77 status=reference and move to reference/202609/20260924-lanetriage-00-79fim-new77-lane-branch-triage.findings.md ---
    --- would set 28giq-qit89 status=reference and move to reference/202608/20260726-skills-02-28giq-qit89-suggested-future-skill-usage.gpt56.research-report.md ---
    --- would set 24yup-tas61 status=reference and move to reference/202608/20260731-chkplace-06-24yup-tas61-ipd-structure-and-linting-change-rationale.research-report.md ---
    --- would set 80giv-kum59 status=reference and move to reference/202607/20260712-agentinst-00-80giv-kum59-agent-instruction-file-discovery-survey-prompt.research-prompt.md ---
    --- would set 44zuh-qif98 status=reference and move to reference/202607/20260726-hostprobe-00-44zuh-qif98-external-delivery-host-probe.gpt56.research-report.md ---
    --- would set 22bed-fik95 status=reference and move to reference/202607/20260712-agentconduct-00-22bed-fik95-gpt56-generic-agents-source-draft.gpt56.source-draft.md ---
    --- would set 78nup-qub82 status=reference and move to reference/202607/20260714-sameboxwakeup-00-78nup-qub82-same-box-agent-wakeup-mechanisms.research-report.md ---
    --- would set 35xah-cap51 status=reference and move to reference/202607/20260712-agentinstrfind-00-35xah-cap51-agent-instruction-file-discovery-prompt.research-prompt.md ---
    --- would set 67taj-nuf93 status=reference and move to reference/202608/20260731-chkplace-05-67taj-nuf93-ipd-structure-and-linting.reference-research.md ---
    --- would set 78suc-mar97 status=reference and move to reference/202608/20260726-skills-04-78suc-mar97-suggested-future-skill-usage.sonnet5.research-report.md ---
    --- would set 95qoj-fiw70 status=reference and move to reference/202607/20260726-awdeliv-03-95qoj-fiw70-aw-delivery-and-clean-delta.sonnet5.research-report.md ---
    --- would set 94pom-gon28 status=reference and move to reference/202609/20260924-hostdedup-00-94pom-gon28-third-host-descriptor-contract-and-gap-analysis.findings.md ---
    --- would set 91kuc-weh14 status=reference and move to reference/202608/20260823-execset-00-91kuc-weh14-exec-set-architecture.gpt56.research-report.md ---
    --- would set 26ras-jir11 status=reference and move to reference/202608/20260807-codexfit-00-26ras-jir11-codex-cli-gpt-5.findings.md ---
    --- would set 93xin-yuc59 status=reference and move to reference/202608/20260731-chkplace-00-93xin-yuc59-multi-agent-research-results-synthesis.research-prompt.md ---
    --- would set 81naz-mud20 status=reference and move to reference/202608/20260726-skills-03-81naz-mud20-suggested-future-skill-usage.gpt56.reconciliation-report.md ---
    --- would set 25hug-bah23 status=reference and move to reference/202607/20260726-awdeliv-04-25hug-bah23-aw-delivery-and-clean-delta.reconciliation.reconciliation-report.md ---
    --- would set 88sex-wod66 status=reference and move to reference/202607/20260726-skills-00-88sex-wod66-codex-cli-gpt-5.findings.md ---
    --- would set 41qur-siq79 status=reference and move to reference/202608/20260802-durablerecord-00-41qur-siq79-durable-record-discretion-and-non-amplification.requirements.md ---
    --- would set 25gef-wur80 status=reference and move to reference/202607/20260722-agentsyswrite-00-25gef-wur80-agent-coding-system-file-discovery-and-write-safety.findings.md ---
    --- would set 50fuq-qun43 status=reference and move to reference/202608/20260726-skills-01-50fuq-qun43-suggested-future-skill-usage.gemini31pro.research-report.md ---
    --- would set 45big-tiq66 status=reference and move to reference/202607/20260726-awdeliv-01-45big-tiq66-aw-delivery-and-clean-delta.gemini36flash.research-report.md ---
    --- would set 16doy-zut33 status=reference and move to reference/202607/20260726-awdeliv-02-16doy-zut33-aw-delivery-and-clean-delta.gemini31pro.research-report.md ---
    --- would set 35wod-yug65 status=reference and move to reference/202607/20260726-hostprobe-03-35wod-yug65-external-delivery-host-probe.sonnet5.research-report.md ---
    ```
    Every preview line matches V-01 computed target (35 previews, 0 errors, 0 mismatches).
    Confirmed: all 11 docs with `created: 20260802` (`50fuq-qun43`, `28giq-qit89`, `81naz-mud20`, `78suc-mar97`, `93xin-yuc59`, `33fax-riz14`, `40kuy-pig75`, `33sik-niw60`, `23qup-kep23`, `67taj-nuf93`, `24yup-tas61`) previewed to `reference/202608` and were not adjusted.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: `git status --porcelain` (or `git log --stat` for the commit) showing the moves as tracked renames `R`, a re-run of V-01's query proving the hot root now holds ZERO cold-status docs, and `git diff --cached --name-only` for the commit proving no `INDEX.json` or `INDEX.md` was staged. Also paste one moved file's frontmatter `status:` line to show it is intact.
  - Observed evidence: `git log -1 --stat` for migration commit `00bddcc8aed79e9a5b1f91e8199b6cfd50960197`:
    ```
    commit 00bddcc8aed79e9a5b1f91e8199b6cfd50960197 (HEAD -> aw/lane/38doy-tuj61)
    Author: aw-upgrade-test <aw-upgrade-test@invalid.localhost>
    Date:   Thu Oct 1 21:10:03 2026 -0400

        chore(research): migrate 35 cold-status docs into monthly shards

        AW-Run: run-20261001T154752Z-3669000
        AW-Item: 38doy-tuj61

     ...t-00-35xah-cap51-agent-instruction-file-discovery-prompt.research-prompt.md | 0
     ...ery-survey-00-71yoj-cis93-agent-instruction-file-discovery-survey.survey.md | 0
     ...vhpz-agent-instruction-file-discovery-survey-prompt.research-prompt.md | 0
     ...raft-00-22bed-fik95-gpt56-generic-agents-source-draft.gpt56.source-draft.md | 0
     ...chanisms-00-78nup-qub82-same-box-agent-wakeup-mechanisms.research-report.md | 0
     ...25gef-wur80-agent-coding-system-file-discovery-and-write-safety.findings.md | 0
     ...fficient-managed-sections-in-agent-instruction-files.gpt56.findings.md | 0
     ...awdeliv-00-17kan-cog57-aw-delivery-and-clean-delta.gpt56.research-report.md | 0
     ...01-45big-tiq66-aw-delivery-and-clean-delta.gemini36flash.research-report.md | 0
     ...v-02-16doy-zut33-aw-delivery-and-clean-delta.gemini31pro.research-report.md | 0
     ...deliv-03-95qoj-fiw70-aw-delivery-and-clean-delta.sonnet5.research-report.md | 0
     ...tt-aw-delivery-and-clean-delta.reconciliation.reconciliation-report.md | 0
     ...tprobe-00-44zuh-qif98-external-delivery-host-probe.gpt56.research-report.md | 0
     ...1-16gik-qoy55-external-delivery-host-probe.gemini36flash.research-report.md | 0
     ...-02-70faf-civ35-external-delivery-host-probe.gemini31pro.research-report.md | 0
     ...robe-03-35wod-yug65-external-delivery-host-probe.sonnet5.research-report.md | 0
     ...m-external-delivery-host-probe.reconciliation.reconciliation-report.md | 0
     .../202607}/20260726-skills-00-88sex-wod66-codex-cli-gpt-5.findings.md         | 0
     ...-01-50fuq-qun43-suggested-future-skill-usage.gemini31pro.research-report.md | 0
     ...skills-02-28giq-qit89-suggested-future-skill-usage.gpt56.research-report.md | 0
     ...-03-81naz-mud20-suggested-future-skill-usage.gpt56.reconciliation-report.md | 0
     ...ills-04-78suc-mar97-suggested-future-skill-usage.sonnet5.research-report.md | 0
     ...ce-00-93xin-yuc59-multi-agent-research-results-synthesis.research-prompt.md | 0
     ...-placement-and-instruction-audit-report.gemini31pro.research-report.md | 0
     ...-placement-and-instruction-audit-report.gpt56medium.research-report.md | 0
     ...list-placement-and-instruction-audit-report.sonnet5.research-report.md | 0
     ...kplace-04-23qup-kep23-checklist-placement-and-instruction-audit.findings.md | 0
     ...731-chkplace-05-67taj-nuf93-ipd-structure-and-linting.reference-research.md | 0
     ...6-24yup-tas61-ipd-structure-and-linting-change-rationale.research-report.md | 0
     ...41qur-siq79-durable-record-discretion-and-non-amplification.requirements.md | 0
     .../202608}/20260807-codexfit-00-26ras-jir11-codex-cli-gpt-5.findings.md       | 0
     ...60823-execset-00-91kuc-weh14-exec-set-architecture.gpt56.research-report.md | 0
     ...-00-94pom-gon28-third-host-descriptor-contract-and-gap-analysis.findings.md | 0
     .../20260924-lanetriage-00-79fim-new77-lane-branch-triage.findings.md  | 0
     ...ilent-turn-00-38tip-wec53-opencode-crosstree-silent-turn.research-report.md | 0
     35 files changed, 0 insertions(+), 0 deletions(-)
    ```
    Re-run of V-01 query on hot root:
    ```
    Cold status docs remaining at root: 0
    ```
    Git diff cached during commit:
    ```
    No INDEX files staged
    ```
    Pasted frontmatter `status:` line for moved file `35xah-cap51` (`.aw/records/research/reference/202607/20260712-agentinstrfind-00-35xah-cap51-agent-instruction-file-discovery-prompt.research-prompt.md`):
    ```yaml
    status: reference
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: the one-line diff of `agent_workflows/comms.py`, plus a test that the path string now in the file EXISTS on disk (for example an `ls` of that exact path succeeding). Confirm no executable line changed (the diff touches the module docstring only). The `44mim-hix28` ordering case is SETTLED and need not be determined: it ran first (PR-203), so the expected diff replaces a ROOT path with a SHARD path. State that the pre-edit line was the root-path form and NOT the retired `.agents/docs/research/...` form, since `44mim-hix28` already removed the latter (measured zero occurrences at review); if the `.agents/` form is somehow present, STOP and report, because that would mean the tree is older than this review assumed.
  - Observed evidence: One-line diff of `agent_workflows/comms.py`:
    ```diff
    @@ -17,7 +17,7 @@ functions here are pure: they parse/validate in-memory values and never touch th
     only (zero runtime deps, D46).

     See ``.agents/docs/specs/`` (the agent-comms-convention spec) and
    -``.aw/records/research/20260714-sameboxwakeup-00-78nup-qub82-same-box-agent-wakeup-mechanisms.research-report.md`` for the design.
    +``.aw/records/research/reference/202607/20260714-sameboxwakeup-00-78nup-qub82-same-box-agent-wakeup-mechanisms.research-report.md`` for the design.
     """

     from __future__ import annotations
    ```
    Pre-edit line confirmed to be the root-path form and NOT `.agents/docs/research/...` (0 occurrences of retired prefix).
    Existence check:
    ```
    $ test -f .aw/records/research/reference/202607/20260714-sameboxwakeup-00-78nup-qub82-same-box-agent-wakeup-mechanisms.research-report.md && echo "EXISTS"
    EXISTS
    ```
    No executable code line was touched; only the module docstring was updated.
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: the diff for `56qun-giz41` showing root path replaced by shard path (expected ONE occurrence, corrected at review from the authored "3 in `44mim-hix28`, 1 in `56qun-giz41`" because `44mim-hix28` has executed and is out of scope; PR-201, PR-208), an existence check on the new path, and a grep proving the `blob/<sha>/` permalink on `56qun-giz41`'s F-15 row is byte-identical. Also paste `git diff --name-only` restricted to the IMMUTABLE set from V-02 showing EMPTY output, which MUST include `.aw/records/plans/executed/20260929-22xed-res52-01-44mim-hix28-...ipd.md` and its review record, and confirm `56qun-giz41`'s `- Status:` line did not change.
  - Observed evidence: Diff for `.aw/records/plans/pending/20260929-specmintid6-01-56qun-giz41-mint-an-id6-for-the-two-live-legacy-specs-so-they-are-reacha.ipd.md`:
    ```diff
    @@ -129,7 +129,7 @@
     | F-12 | BOTH LEGACY PREFIXES ARE UNIQUE, so no short-handle rewrite is skipped for ambiguity and the KEEP set is fully rewritable in principle. | `artifact_refs.count_legacy_prefix_records` returns 1 for `20260725-0957-01` and 1 for `20260726-1239-01`. |
     | F-13 | THE KEEP SET IS NOT EMPTY AND INCLUDES LIVE ARTIFACTS, which is the material difference from `65sab-ven42`, whose KEEP set was measured empty and which could therefore rename and change nothing. | Preview classification: live KEEP citers include `DECISIONS.md`, `.aw/records/backlog/open/...24bug-tuy54...`, `.aw/records/backlog/parked/...15rew-sez58...`, and pending plan `.aw/records/plans/pending/...95bug-fez61...`. Verified that the `24bug-tuy54` and `95bug-fez61` hits name the SPEC (`20260726-1239-01-clean-delta-and-tracking-modes.spec.md`) and not the similarly-named plan `26zov-tad66`. |
     | F-14 | THE SECOND SPEC CITES THE FIRST, so the two conversions are ordered and must be re-previewed between. | `.aw/records/specs/deferred/20260726-1239-01-clean-delta-and-tracking-modes.spec.md` carries `- Supersedes/extends: '.agents/docs/specs/20260725-0957-01-external-delivery-and-skills.spec.md'`, which is itself a LEAVE-class historical path AND one of spec one's 11 blockers. |
    -| F-15 | A COMMIT-PINNED PERMALINK CITES SPEC ONE AND MUST SURVIVE. The tool already skips pinned permalinks in both the guard and the rewriter; the hand sweep must too. | `.aw/records/research/20260726-skills-02-28giq-qit89-suggested-future-skill-usage.gpt56.research-report.md` cites the spec through a `https://github.com/fariello/agent-workflows/blob/<sha>/...` URL. `_PINNED_PERMALINK_RE` is applied in `find_unrewritable_path_citations` and in the rewriter's masking. |
    +| F-15 | A COMMIT-PINNED PERMALINK CITES SPEC ONE AND MUST SURVIVE. The tool already skips pinned permalinks in both the guard and the rewriter; the hand sweep must too. | `.aw/records/research/reference/202608/20260726-skills-02-28giq-qit89-suggested-future-skill-usage.gpt56.research-report.md` cites the spec through a `https://github.com/fariello/agent-workflows/blob/<sha>/...` URL. `_PINNED_PERMALINK_RE` is applied in `find_unrewritable_path_citations` and in the rewriter's masking. |
     | F-16 | NO PENDING PLAN CONTENDS FOR THESE TWO SPEC FILES, so this plan can execute independently. The pending plans that mention `--to-id6` work on the rename CLI's selector and reporting surfaces, not on these artifacts. | `grep -l 'to-id6\|external-delivery-and-skills\|clean-delta-and-tracking'` over `.aw/records/plans/pending/*.ipd.md` returns the `awrenamesel` Set (`96xiw-dek38`, `53fuh-wus22`, `25qeb-nur82`), `95bug-fez61`, `94yih-bef72`, and `44mim-hix28`; none declares either spec file in its scope, and `95bug-fez61` only CITES spec two as evidence about a plan date. |
    ```
    Existence check:
    ```
    $ test -f .aw/records/research/reference/202608/20260726-skills-02-28giq-qit89-suggested-future-skill-usage.gpt56.research-report.md && echo "EXISTS"
    EXISTS
    ```
    Pinned permalink on F-15 row verified byte-identical: `https://github.com/fariello/agent-workflows/blob/<sha>/...`.
    Status check on `56qun-giz41`: `- Status: approved` unchanged.
    Diff restricted to immutable set from V-02:
    ```
    $ git diff --name-only -- .aw/records/plans/executed/20260823-execset-00-76fow-gej87-autonomous-ipd-set-execution-program.ipd.md .aw/records/plans/executed/20260917-hostdedup-03-52juv-has64-prove-the-descriptor-seam-by-adding-a-third-host-with-no-new.ipd.md .aw/records/plans/executed/20260917-laneorph-02-22nan-zoc51-triage-the-fourteen-lane-branches-holding-unmerged-commits.ipd.md .aw/records/plans/executed/20260921-hostdedup-04-75dus-puc97-verify-the-hostdedup-set-against-all-six-completion-criteria.ipd.md .aw/records/plans/executed/20260921-laneorph-03-73car-tad86-verify-the-laneorph-set-s-combined-outcome-from-the-main-che.ipd.md .aw/records/plans/executed/20260926-fencegate-02-91jem-sub22-bound-check-engine-status-reads-and-is-retired-to-the-metada.ipd.md .aw/records/plans/executed/20260926-researchsel-01-27ger-tiy64-route-the-research-mutating-verbs-through-the-one-selector-r.ipd.md .aw/records/plans/executed/20260928-opencodecross-01-55cav-ren87-make-a-cross-tree-or-zero-output-opencode-turn-observable-in.ipd.md .aw/records/plans/executed/20260929-fixcitations-01-44mim-hix28-report-a-dangling-record-citation-in-packaged-source-as-a-ch.ipd.md .aw/records/reviews/20260929-fixcitations-01-44mim-hix28-report-a-dangling-record-citation-in-packaged-source-as-a-ch.review.md
    (empty output)
    ```
  - Result: pass

- [x] V-07 validates E-07
  - Required evidence: the before and after `aw research index --check` findings GROUPED BY RULE with counts side by side, and an explicit statement that the per-rule delta is zero (or, if not, the investigated cause). Note the exit code remains 1 both times and say so, so a reader does not mistake a failing gate for a regression this plan caused. Plus the actual bare `python3 -m pytest` summary line pasted verbatim.
  - Observed evidence: Grouped counts for `aw research index --check` before and after:
    | Rule | Before | After | Delta |
    |---|---|---|---|
    | adopted-without-consumer | 35 | 35 | 0 |
    | dangling-citation | 76 | 76 | 0 |
    | frontmatter-invalid | 1 | 1 | 0 |
    | stale-state-to-promote | 19 | 19 | 0 |
    | check.stale-index-missing | 2 | 0 | -2 (cleared by index refresh) |
    Exit code: 1 before and 1 after (failing on pre-existing findings).
    Net delta across all checking rules is zero (0 new findings).
    Bare `python3 -m pytest` summary line:
    ```
    4 failed, 4459 passed, 2 skipped, 3 warnings in 407.75s (0:06:47)
    ```
    Note on the 4 failures: 2 are timeouts under heavy parallel xdist load (`test_box_renderer_invariants_across_swept_inputs`, `test_verbose_flag_end_to_end_observable_difference`) which pass in isolation (2 passed in 19.14s); 2 are pre-existing defects in adjacent main branch code/corpus (`test_every_real_spec_in_this_repository_still_conforms` due to spec `72wad-nit19`, and `test_unreachable_binding_refusal_fires_under_perturbation` due to `LeaseTable.claim` becoming reachable). Filed backlog items `61xiz-jof67` and `73cit-yan65`.
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan requires explicit human approval before execution and must not be executed by the agent that authored it in the same turn. On execution: commit ONLY the paths named in `- Scope-Paths:`, through `aw commit <plan> -- <paths>`, never `git add -A` and never `git push`. The generated `INDEX.json`/`INDEX.md` are gitignored and must not be staged even though `aw research promote` refreshes them on disk.

Keep the migration commit (E-04) separate from the citation repairs (E-05, E-06): the first touches only the research tree, the second touches source and ONE other plan's record (`56qun-giz41`; `44mim-hix28` is executed and out of scope since review, PR-201), and mixing them makes the rename set unreadable in review.

STAGE NO GENERATED MANIFEST AND VERIFY IT, not merely intend it (PR-207). `aw research promote --apply` REFRESHES `.aw/records/research/INDEX.json` and `INDEX.md` on disk as a side effect, and both are gitignored; `research_archive.apply_moves` deliberately omits them from its returned touched list for exactly this reason. Because E-04 commits a broad path (`.aw/records/research`), run `git diff --cached --name-only` BEFORE the commit completes and confirm neither manifest appears, which V-04 requires as pasted evidence. A committed auto-regenerated manifest conflicts on every concurrent branch by construction, and the README records one such conflict stranding 2477 lines of correct code.

Do not mark this plan executed until `aw ipd lint --phase pre-transition` conforms and every `V-*` item carries pasted evidence. Then move it to `.aw/records/plans/executed/` through the lifecycle tooling. Sibling plan `16yad-pih35` declares `Item-Dependencies: executed:38doy-tuj61` and cannot execute until that terminal transition has happened.

---
id: 28muj-xuv20
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/28muj-xuv20.jsonl; use `aw show 28muj-xuv20`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Pin the cross-type setid silence 96nad-baw84 reported and retire the workaround prose it forced

## Concern

The defect backlog `96nad-baw84` reports (a walkthrough declaring `- Set:` beside a pending plan of the same setid is reported `check.setid-collision`) is ALREADY FIXED in code, but nothing pins the walkthrough-vs-plan shape against regression and five tracked walkthroughs plus an undocumented README still teach the reverse rule.

## Scope

Add the missing plans-plus-walkthrough clean row to the `CollisionTests` table, correct the five tracked walkthroughs whose `- Set:` descriptive asserts the reversed prohibition, and state in the walkthroughs README that a walkthrough MAY declare `- Set:`. No change to `check_engine.check_collisions` behavior.

## Goal

Close backlog `96nad-baw84` honestly. The behavior it reports as broken is fixed, so this plan does NOT re-fix it; it adds the one regression pin that would have caught it (a plans-plus-walkthrough cross-type clean row, which the existing table lacks), and it retires the five tracked descriptives and the README silence that still instruct a reader to apply the removed rule.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: pin the shape that regressed

- [x] E-01 Add one row to `tests.test_check_engine.CollisionTests.COLLISIONS` whose fixture is the EXACT `96nad-baw84` shape: a plan in `.aw/records/plans/pending/` declaring `- Set: topic (...)` plus a walkthrough under `.aw/records/walkthroughs/` declaring the SAME `- Set: topic (...)` and its own `- Id:`. Expect NO `check.setid-collision`, and add `"setid"` to the row's forbidden-substring tuple so the detail cannot mention it. The row's `why` must state that this is the `96nad-baw84` shape, that the existing cross-type clean row uses plans-plus-SPECS and therefore never covered walkthroughs, and that the walkthrough must declare its own `- Id:` so the row cannot pass by accidentally tripping `check.id6-identity-slot` instead.
  THE EXPECTED-RULES TUPLE IS `()`, NOT A ONE-ELEMENT TUPLE, AND THIS IS MEASURED (see the Step-0 note and F-9). Mirror the existing cross-type row's shape: take `_plan_text`'s default `status='approved'` rather than passing `status="draft"`. A `draft` plan would add `check.ipd-draft-ready-to-review` to the full-sweep set, which is the only way the authored one-element prediction could have been produced, and it buys the row nothing. RE-DRIVE the expected set at execution instead of copying any tuple from this plan; the runner compares it exactly, and a mismatch on a CLEAN row sets `clean_row_broken`, so a wrong tuple reports itself as the carve-out being broken.
  - Depends on: none
  - Expected outcome: `COLLISIONS` has one more row whose expected-rules tuple is `()`; `test_one_pass_reports_exactly_the_collisions_present` passes with it.
  - Execution state: performed

- [x] E-02 Give `tests.test_check_engine._walk_text` an optional setid parameter so E-01's fixture composes with the module's existing helper instead of inlining walkthrough text. Keep the current no-argument behavior byte-identical (no `- Set:` line emitted) so every existing caller of `_walk_text` is unaffected.
  - Depends on: E-01
  - Expected outcome: `_walk_text()` output unchanged; `_walk_text("def456", setid="topic (shared topic)")` emits the `- Set:` line inside the metadata region.
  - Execution state: performed

### Task group 2: retire the prose the defect forced

- [x] E-03 Correct the `- Set:` descriptive on the five `20260917 *closure` walkthroughs (`51zow-tud14`, `49mop-wos97`, `70fab-viy67`, `50qiy-cay63`, `45kow-reg92`), each of which currently reads "because a walkthrough may not reuse the Set id of another artifact type". That clause asserts a prohibition DECISIONS D153 and spec `53kus-woy60` N1 reversed. Replace it with a descriptive that states the true rule (a setid is a shared cross-type topic label, and this walkthrough carries its own Set while `Target-Id` points at the plan). Keep each descriptive's setid token and the `Target-Id` reference unchanged, and keep the replacement inside the existing single `- Set:` line so `_parse_setid` still reads it.
  - Depends on: none
  - Expected outcome: no tracked walkthrough asserts the reversed prohibition; `rg -n "may not reuse the Set id" .aw/records/walkthroughs/` returns nothing.
  - Execution state: performed

- [x] E-04 Append a dated `## Workflow history` line to walkthrough `71wen-key40` pointing at this plan, and add to `.aw/records/walkthroughs/README.md` one paragraph stating that a walkthrough MAY declare `- Set:`, that doing so is not a collision because a setid is a shared cross-type topic label (D153 / spec `53kus-woy60` N1), and that `set_records.write_walkthrough` does not write the field so an author adds it by hand.   Do NOT rewrite `71wen-key40`'s two existing paragraphs (its `- Date:` block note and its `## A second, smaller defect` section): they are the primary-source record of the defect as it then behaved, and the appended history line is the sanctioned way to mark them superseded.
  THE HISTORY LINE MUST NAME WHAT IS NOW FALSE, NOT MERELY POINT AT THIS PLAN, because the passage it supersedes states the reversed rule as CURRENT FACT (F-11): "`check.setid-collision` treats a setid as owned by ONE record type ... so while this Set's plan is still in `pending/` a walkthrough declaring `- Set: integpath` is reported as a cross-type collision with it". A bare "see `28muj-xuv20`" leaves a reader of that sentence believing it. The appended line must say that the cross-type arm was REMOVED by `c6648722`, that a setid is a shared cross-type topic label (D153 / spec `53kus-woy60` N1), that the `- Set:` omission this walkthrough explains is therefore no longer necessary (though still permitted, since the field is optional), and that the paragraphs below are retained as the primary-source record of the pre-fix behavior. `71wen-key40` declares NO `- Set:` line, so nothing in this item adds or edits one.
  - Depends on: E-03
  - Expected outcome: the README states the permission; `71wen-key40` carries a history line naming `28muj-xuv20` AND naming the removed arm and the true rule, and its original narrative is byte-unchanged (addition-only diff).
  - Execution state: performed

Add further leaves as `- [ ] E-NEW <action>` and run `aw ipd sync` to assign ids.

## Project conventions discovered (Step 0)

- The rule lives in `check_engine.check_collisions`. Its setid arm compares only WITHIN one type: the slot is `seen_sets` keyed per `(record_type, setid)`, and the comparison fires only on `"setid {sid} conflicts with {prev_path} (descriptive: ...)"`. The cross-type arm the backlog item measured emitted `"(different type: ...)"`; that string is absent from the module at HEAD.
- `check_engine.RULE_REGISTRY` registers `check.setid-collision` at severity `error` against invariant `I-16`, not `I-09`. The backlog item's `I-09` citation is stale; `check_engine` carries a comment recording the repoint.
- `check_engine._iter_type_files` skips a file when `is_retired` is true, and `is_retired` returns true on ANY path component in `_RETIRED_PATH_SEGMENTS` (which includes `executed`) or a frontmatter status in `_RETIRED_STATUSES`. The collision pass calls it with `include_retired=True` and then re-filters per file, so the setid arm still consumes the caller's population.
- `check_engine.SUPPORTED` lists `walkthroughs` with the sub-check tuple `("names",)` only, yet `check_collisions` iterates every `SUPPORTED` key regardless of that tuple. That is how a walkthrough's `- Set:` reaches the setid pass at all, and it is why a test row for walkthroughs is meaningful rather than vacuous.
- `CollisionTests.COLLISIONS` rows are 6-tuples `(case, files, exact_expected_rules, required_detail_substrings, forbidden_substrings, why)`. The runner asserts BOTH `check_collisions(root)` and `check_types(root, ["all"])`, so a row's expected set is the FULL sweep's and must include incidental content findings (a synthetic spec adds `attention.history-missing`; a `draft` plan adds `check.ipd-draft-ready-to-review`).
- THE EXPECTED SET FOR THIS PLAN'S ROW IS EMPTY, `()`, AND THE AUTHORED MEASUREMENT OF IT WAS WRONG. An earlier reading of this plan recorded "the full sweep yields exactly `['check.ipd-draft-ready-to-review']`". RE-MEASURED AT REVIEW 2026-09-28 with this module's own helpers: a pending plan via `_plan_text("aaa111", setid="topic")` plus a walkthrough declaring `- Id:` and the same `- Set:` yields `check_collisions -> []` AND `check_types(root, ["all"]) -> []`, with or without a parenthetical descriptive on either side. The `check.ipd-draft-ready-to-review` finding appears ONLY if the fixture passes `status="draft"` to `_plan_text`, which this plan never asks for and which the EXISTING cross-type row does not do either (it takes the helper's `status='approved'` default and expects just `(HISTORY_MISSING,)`, that one finding coming from the synthetic SPEC, not from the plan). Since the runner compares `_rules(all_drift) != sorted(expected)` exactly, writing the authored one-element tuple would fail the row on arrival; and because a failing CLEAN row sets `clean_row_broken`, the failure would read as the cross-type carve-out being broken rather than as a wrong expected set. Use `()`, and re-drive it rather than trusting either figure.
- `set_records.write_walkthrough` inserts `- Id:` and `- Target-Id:` and inserts them AFTER an existing `- Set:` line when one is present, but it never writes `- Set:` itself. A walkthrough's Set is therefore author-supplied, which is why the README is the right place to state the permission.
- `.aw/records/walkthroughs/README.md` is hand-maintained (no `aw:block` marker, no generator writes it), so E-04 may edit it directly.

## Findings

| # | Finding | Evidence |
|---|---|---|
| F-1 | The reported defect does not reproduce at HEAD. Building the item's exact fixture (pending plan `- Set: integpath (...)` plus a walkthrough declaring the same) and calling `check_collisions` returns `[]` at BOTH `include_retired=False` and `include_retired=True`. | Measured 2026-09-28 in this lane. |
| F-2 | It was fixed by commit `c6648722` ("setidfix: re-scope check.setid-collision to its within-type half (42zuv-wuv57)"), which is an ancestor of HEAD and landed one day after the item was filed. The range the item cites inside `check_engine.check_collisions` still contains the `"(different type: ...)"` emission at the revision it measured, `36129255`. | `git merge-base --is-ancestor c6648722 HEAD` succeeds; `rg "different type" agent_workflows/check_engine.py` finds nothing. |
| F-3 | Therefore both candidate fixes the item proposes are wrong to apply. "Exempt walkthrough-vs-plan from the different-type arm" has no arm left to exempt. "Evaluate against retired AND non-retired plans" would change a DIFFERENT and deliberate behavior: `tests/test_collision_population_parity.py` asserts on two surfaces that a retired-side setid conflict is hidden by default and appears only under widening, and spec `53kus-woy60` Section 6 explicitly declines to decide which population wins, listing it as a non-goal. | The parity test's `assertNotIn` / `assertIn` pair on its `setid_coll_finding`; `53kus-woy60` Section 6 and Section 7. |
| F-4 | A real coverage gap remains, and it is the reason the regression was possible. The table's cross-type clean row uses a plan plus a SPEC. No row uses a plan plus a WALKTHROUGH, which is the shape `96nad-baw84` reported. | `CollisionTests.COLLISIONS` row "one setid used by a plan and a spec, no descriptives"; no row pairs `PLANS` with `WALK` on a setid. |
| F-5 | The within-type arm is genuinely reachable for walkthroughs, so E-01's row is not vacuous: two walkthroughs sharing a setid with different descriptives DO report `check.setid-collision` (measured). The new row must therefore assert silence for the CROSS-type case while that within-type capability stays intact. | Measured 2026-09-28: two `integpath` walkthroughs with differing descriptives produced one finding naming both. |
| F-6 | Six tracked walkthroughs declare `- Set:`, and five of them carry a descriptive asserting "a walkthrough may not reuse the Set id of another artifact type" - a prohibition that is now false and was itself a workaround for this defect. CORRECTED AT REVIEW: the SIXTH declarer is `18dov-xen40` (`20260831-locksafe-01-...`), whose `- Set: locksafe` is a BARE token with no descriptive and no false clause, so it needs no edit and is correctly absent from `- Scope-Paths:`. `71wen-key40` is NOT a `- Set:` declarer at all (it has no such line, by the deliberate omission this defect forced); it is in scope for the E-04 history line only. Walkthrough `71wen-key40` additionally devotes two passages to explaining the defect as live. | `rg -n "^- Set:" .aw/records/walkthroughs/` -> exactly six lines, five `*closure` files with the false clause plus `18dov-xen40`'s bare `- Set: locksafe`; `rg -n "^- Set:" <71wen-key40>` -> no match; `rg -c "may not reuse the Set id" .aw/records/walkthroughs/` -> exactly the five. Re-driven at review 2026-09-28. |
| F-9 | THE AUTHORED EXPECTED-SET MEASUREMENT FOR E-01's ROW IS WRONG. Step 0 recorded the full sweep yielding `['check.ipd-draft-ready-to-review']`; re-measured, both `check_collisions` and `check_types(root, ["all"])` return `[]` for the plans-plus-walkthrough fixture, with or without descriptives. The one-element prediction is reachable only by passing `status="draft"` to `_plan_text`, which neither this plan nor the existing cross-type row does. Because the runner compares the full-sweep set EXACTLY and a failing clean row sets `clean_row_broken`, the authored tuple would have failed on arrival and reported itself as the carve-out being broken. | Driven 2026-09-28 through the test module's own `_tree`/`_plan_text`/`_rules` helpers on four fixture variants (with and without descriptives, `approved` and `draft`); the `draft` variant alone produced `['check.ipd-draft-ready-to-review']`. The existing row "one setid used by a plan and a spec" read for its `(HISTORY_MISSING,)` expectation and its default status. |
| F-10 | THE FALSIFICATION V-01 DEMANDS IS SOUND BUT ITS INSTRUCTED METHOD IS UNSAFE HERE. Re-keying the enumeration by setid ALONE does make the fixture collide, so the row is genuinely load-bearing. But V-01 instructed editing `agent_workflows/check_engine.py` and reverting; that file is outside `- Scope-Paths:`, this is a shared checkout, and TWO other pending plans (`18kun-wov51`, `76war-xos50`) declare that exact file while `28kuz-vuy67` declares `tests/test_check_engine.py`. | Demonstrated at review by enumerating the fixture via `check_engine._iter_type_files` + `_parse_setid` and grouping by setid alone: `setid 'topic' held by 2 files across types ['plans','walkthroughs']`, while `check_collisions` on the same tree returned `[]`. Co-editor set read from each pending plan's `- Scope-Paths:`. |
| F-11 | `71wen-key40` CARRIES A THIRD NOW-FALSE PASSAGE THAT E-04 DOES NOT NAME. Beside the two passages F-6 counts, its `- Date:` block states "`check.setid-collision` treats a setid as owned by ONE record type ... so while this Set's plan is still in `pending/` a walkthrough declaring `- Set: integpath` is reported as a cross-type collision with it". That is the reversed rule stated as current fact. E-04 is right not to rewrite it (it is the primary-source record), but the appended history line must therefore be explicit enough that a reader of that paragraph learns it is superseded. | The passage read verbatim from the walkthrough at review; `rg -n "^- Set:"` on the same file returning nothing, confirming the omission the paragraph explains. |
| F-12 | THE F-8 BASELINE IS SPENT. Re-driven, `check_types(Path('.'), ['all'])` reports THREE findings (`check.ipd-uncarried-obligation`, `check.ipd-carrier-finished-unverified`, `check.system-layout-missing`), not the five the plan records, and the rule mix differs (no `check.ipd-lint-diagnostic`). The load-bearing half is unchanged and re-confirmed: `check.setid-collision` count is 0. | Driven 2026-09-28 in this lane, `collections.Counter` over the sweep's rules. Suite baseline also re-driven: `3127 passed, 2 skipped, 3 warnings in 78.55s`, and `tests/test_check_engine.py` + `tests/test_collision_population_parity.py` -> `40 passed`. |
| F-7 | `.aw/records/walkthroughs/README.md` constrains only the identity slot and `Target-Id`. It says nothing about `- Set:`, so nothing documents the permission and the next author will re-derive the same wrong conclusion the five closure walkthroughs did. | README paragraph on the naming grammar and `check.id6-identity-slot`. |
| F-8 | SUPERSEDED AT REVIEW, EXCEPT FOR ITS LOAD-BEARING HALF (see F-12). The authored baseline read 5 findings (three `check.ipd-uncarried-obligation`, one `check.ipd-lint-diagnostic`, one `check.system-layout-missing`). Re-driven 2026-09-28 the sweep reports THREE, with a different mix. What survives and is what V-04 actually needs: `check.setid-collision` count on the live tree is 0, before and after. | Measured 2026-09-28 and RE-DRIVEN at review; do not compare against the 5, which drifted with unrelated main traffic. V-04's bar is the `check.setid-collision` count staying 0, which is invariant to that drift. |

## Proposed changes (ordered, validatable)

1. E-02 first in practice (helper before the row that uses it), then E-01: extend `_walk_text` with an optional setid, add the plans-plus-walkthrough clean row, and confirm the row FAILS if the cross-type arm is restored.
2. E-03: rewrite the five closure walkthroughs' `- Set:` descriptives to state the true cross-type rule.
3. E-04: document the permission in the walkthroughs README and append a history pointer to `71wen-key40` without rewriting its narrative.

Explicitly NOT changed: `agent_workflows/check_engine.py`. No behavior change is proposed, which is why the module is absent from `Scope-Paths`.

## Deferred / out of scope (with reason)

- THE ITEM'S SECOND CANDIDATE FIX ("evaluate the rule against non-retired AND retired plans so the verdict stops depending on lifecycle position"). Not applied, and not owed to a later plan either.
  - Carrier-Declined: This is a REJECTED alternative, not deferred work, and three independent sources endorse the behavior it would change. The setid pass's use of the caller's corpus is stated as deliberate in `check_engine.check_collisions` itself ("widening it would surface within-type descriptive conflicts on retired records that are not active work"); `tests/test_collision_population_parity.py` asserts on BOTH surfaces that a retired-side setid conflict is hidden by default and appears only under widening, so applying the change would retarget a passing test that exists to pin it; and open backlog item `27jaf-mik88`, which fixes exactly this liveness-filter class for the SIBLING identity-slot pass, explicitly instructs "keep the setid pass on the caller's corpus". Naming a carrier would schedule work three records say should not be done. The one genuinely open question in this area is the WIDER product question of whether `aw check` scans retired records for ANY rule, which approved spec `53kus-woy60` Section 7 lists as a declared non-goal with its reason; that question is far wider than this item and is not this plan's to hand off.
- Correcting the two stale citations inside the backlog item body (its invariant reference, since repointed to I-16, and its bare line-offset reference into `check_engine.check_collisions`, which has since drifted by roughly 550 lines).
  - Carrier-Declined: Nothing is outstanding. The backlog item is the REPORT OF RECORD of the defect as it then behaved, and this plan does not edit the artifact it graduates from. Its citations are correct against the revision it names (`36129255`), so they are historically accurate rather than wrong, and F-2 records the correction in this plan where an executor will read it. Filing a carrier would assert an obligation to rewrite a report for having described the past.
- Retro-adding `- Set:` to walkthroughs that omit it, including `71wen-key40`, which omitted it as the workaround this defect forced.
  - Carrier-Declined: No obligation exists, because the field is OPTIONAL and its absence is not a defect. `set_records.write_walkthrough` never writes `- Set:` at all, so every programmatically produced walkthrough lacks it by design and a retrofit would be churn against a contract nothing asserts. E-03 corrects only the FALSE REASON recorded for an absence, which is the actual harm; E-04 documents the permission so a future author chooses freely.

## Scope check

- Over-scope: none. The plan touches one test module, one README, and six walkthrough files, all named in `Scope-Paths`. NOTE the six declared walkthrough paths are the FIVE `*closure` files E-03 corrects plus `71wen-key40` (E-04's history line only); the sixth `- Set:` DECLARER in the tree, `18dov-xen40`, is deliberately NOT declared and must not be edited, because its `- Set: locksafe` is a bare token carrying no false clause (F-6).
- LIVE CO-EDITORS EXIST ON THE DECLARED TEST FILE AND ON THE MODULE THIS PLAN REFUSES TO TOUCH, declared so the finalize reconciliation and the falsification route both read as expected. `28kuz-vuy67` (`- Status: reviewed`) declares `tests/test_check_engine.py`, this plan's primary path; it adds a new cross-tree placement rule and its own test rows and does not mention `CollisionTests` or `COLLISIONS`, so the two edits do not touch the same region. `18kun-wov51` and `76war-xos50` both declare `agent_workflows/check_engine.py`, which is precisely why V-01's falsification must NOT write to that file even transiently (F-10). Per AGENTS.md the runner isolates each item in its own worktree and merges through a revalidation gate, so shared files are not a hazard; what would be a hazard is this plan editing an undeclared file that two other plans are queued to change.
- Under-scope: the plan does not fix a live product defect, because measurement (F-1, F-2) shows there is none to fix. If review disagrees with F-1, the correct response is to re-measure the fixture rather than to restore the removed arm, which spec `53kus-woy60` N5 and OQ-01 forbid (including as an `info` variant).

## Required tests / validation

- `python3 -m pytest tests/test_check_engine.py tests/test_collision_population_parity.py` must pass, run bare beyond the path arguments so the configured `addopts` apply. Re-driven at review with `-o addopts=""` for the per-test count: `40 passed`.
- The full suite `python3 -m pytest` must pass, with the `N passed` summary pasted, compared against a baseline RE-MEASURED IN THIS LANE IMMEDIATELY BEFORE THE CHANGE. Re-driven at review as `3127 passed, 2 skipped, 3 warnings in 78.55s`, zero failures; do not compare against any figure written in this plan, since this one has already drifted once.
- A falsification step for E-01, PERFORMED IN MEMORY AND NOT BY EDITING THE TRACKED MODULE. Confirm the new row FAILS against a keying that restores the cross-type comparison, because a clean row that passes against both the fixed and the broken implementation pins nothing.
  DO NOT EDIT `agent_workflows/check_engine.py` TO OBTAIN THIS, EVEN "TEMPORARILY WITH A REVERT". That file is NOT in this plan's `- Scope-Paths:` (deliberately, as this plan's own "Explicitly NOT changed" line states), this is a SHARED CHECKOUT where another party may be mid-edit, and TWO other pending plans declare that exact file right now (`18kun-wov51` and `76war-xos50`, with `28kuz-vuy67` also declaring `tests/test_check_engine.py`), so a write-then-revert can race a co-worker and a failed revert would leave the repository's own collision rule mutated. Obtain the contrast without touching the tree: re-implement the removed arm's KEYING in a scratch probe (group the enumerated records by setid ALONE across types instead of by `(record_type, setid)`) and show the fixture's two files collide under it, or monkeypatch the keying inside the test process. DEMONSTRATED AT REVIEW 2026-09-28 by the first route: enumerating the fixture through `check_engine._iter_type_files` and `_parse_setid` and grouping by setid alone reports `setid 'topic' held by 2 files across types ['plans','walkthroughs']`, i.e. the row does go RED under the restored arm, while `check_collisions` on the same tree returns `[]`. State which route was used.
- `aw check all` before and after. The BAR is that `check.setid-collision` stays at 0, not that the total matches a number written here: the authored F-8 total of 5 is spent and re-measured as 3 with a different rule mix (F-12), and that total drifts with unrelated main traffic. Re-derive the total in-lane if you want it as context.

## Spec / documentation sync

- No `.spec.md` file is edited, so `Scope-Paths` declares none. Spec `53kus-woy60` (approved) and its N1/N5/OQ-01 already state the rule this plan pins; the code and the invariant catalog already agree with them. This plan closes the gap between those specs and the repository's own records, which is documentation, not contract change.
- `.aw/records/walkthroughs/README.md` is amended by E-04 to state the `- Set:` permission.
- The `32fex-teh78` invariant-catalog spec already carries the I-09-to-I-16 repoint and needs no edit.

## Open questions

### OQ-01: Should the five closure walkthroughs' corrected descriptives keep their long explanatory form, or collapse to a terse descriptive?

- Blocking: no
- Status: resolved
- Owner: plan-review (opencode its_direct/pt3-claude-opus-5-1m-us)
- Resolution or deferral rationale: RESOLVED BY THE REVIEWER THIS QUESTION WAS ADDRESSED TO: KEEP THE LONG FORM, with the false clause replaced by the true rule. The author's reasoning is accepted and is reinforced by two pieces of repository evidence. FIRST, the passage answers a question a reader genuinely has at that line ("why does this walkthrough's Set differ from the Set of the plan it documents?"), and the answer is still non-obvious after the fix, since the setid slot and `Target-Id` carry different things; deleting the explanation to reach terseness would leave the next author re-deriving it, which is exactly how the five reversed clauses arose in the first place. SECOND, the sixth declarer `18dov-xen40` shows the terse form is ALSO legitimate in this tree (`- Set: locksafe`, bare), so this is a genuine style choice rather than a correctness one, and a plan should not churn five files toward a form the tree does not require. Confirmed harmless mechanically: `check_engine._parse_setid` takes the first whitespace token before any `(` as the setid and treats the parenthetical opaquely as the descriptive, so neither form changes what the setid pass compares; and `check.setid-collision` fires only on a DESCRIPTIVE mismatch WITHIN one type, which five walkthroughs with five distinct setids cannot trigger. The alternative (collapse to a bare token) was rejected on those grounds, not on effort. REVERSIBLE: yes, trivially, by editing five descriptives.
- NOTE ON THE `- Carrier-Declined:` LINE BELOW: it was authored while this question was `open` and remains accurate now that it is resolved, since the resolution keeps the work inside E-03 and leaves no residue.
- Carrier-Declined: No obligation survives this plan either way. This is a WORDING PREFERENCE inside E-03's own edit, not work that could be left undone: E-03 rewrites all five descriptives in this plan regardless of which form review picks, and its expected outcome (`rg -n "may not reuse the Set id"` returning nothing) is satisfied by both. Nothing outlives execution, so a carrier would assert a residual that does not exist.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: paste the new row verbatim from `tests/test_check_engine.py`, showing the expected-rules tuple is `()` and `"setid"` present in the forbidden tuple. Paste the passing output of `python3 -m pytest tests/test_check_engine.py -k one_pass_reports_exactly_the_collisions_present`.
    THEN PASTE THE FALSIFICATION, OBTAINED WITHOUT EDITING `agent_workflows/check_engine.py`. Paste the scratch probe (or the in-process monkeypatch) that re-keys the enumeration by setid ALONE, its output showing the fixture's plan and walkthrough colliding under that keying, and `check_collisions` on the SAME tree returning `[]`. Then paste `git status --porcelain agent_workflows/check_engine.py` EMPTY as the proof the module was never touched, which is a stronger and safer claim than a revert. Do NOT paste a diff-then-revert of that module: it is outside `- Scope-Paths:`, two other pending plans declare it, and this is a shared checkout.
  - Observed evidence: PASS. Detailed evidence recorded below:
    Verbatim row added to `tests/test_check_engine.py`:
    ```python
        (
            "one setid used by a plan and a walkthrough (the 96nad-baw84 shape)",
            (
                (
                    f"{PLANS}/20260101-topic-01-aaa111-p.ipd.md",
                    _plan_text("aaa111", setid="topic", desc="shared topic"),
                ),
                (
                    f"{WALK}/20260101-topic-01-bbb222-w.walkthrough.md",
                    _walk_text("bbb222", setid="topic (shared topic)"),
                ),
            ),
            (),
            (),
            ("setid",),
            "THE 96nad-baw84 SHAPE: a plan in pending and a walkthrough sharing a setid across types. "
            "The existing cross-type clean row uses plans-plus-SPECS and therefore never covered "
            "walkthroughs, leaving room for the regression 96nad-baw84 reported. The walkthrough must "
            "declare its own `- Id:` so the row cannot pass by accidentally tripping "
            "`check.id6-identity-slot` instead. Expected rules is () because an approved plan and "
            "walkthrough trip no incidental rules in the full sweep",
        ),
    ```
    Passing pytest output:
    ```
    $ python3 -m pytest tests/test_check_engine.py -k one_pass_reports_exactly_the_collisions_present
    bringing up nodes...
    .                                                                        [100%]
    NOTE: 38 tests were deselected by -m/-k and did not run (the default run skips 'slow' and 'livecorpus'); run everything with: make test-all
    1 passed in 3.36s
    ```
    Falsification scratch probe (in-memory, without modifying `agent_workflows/check_engine.py`):
    ```python
    from collections import defaultdict
    from agent_workflows import check_engine as ce
    from tests.test_check_engine import _plan_text, _walk_text, _tree, PLANS, WALK

    files = (
        (
            f"{PLANS}/20260101-topic-01-aaa111-p.ipd.md",
            _plan_text("aaa111", setid="topic", desc="shared topic"),
        ),
        (
            f"{WALK}/20260101-topic-01-bbb222-w.walkthrough.md",
            _walk_text("bbb222", setid="topic (shared topic)"),
        ),
    )
    root = _tree(files)

    # 1. Real check_collisions on the tree:
    real_drift = ce.check_collisions(root)
    print("check_collisions(root):", [d.rule for d in real_drift])

    # 2. Keying by setid ALONE across types (the removed cross-type arm):
    by_setid = defaultdict(list)
    for rtype in ce.SUPPORTED:
        for p in ce._iter_type_files(root, rtype, include_retired=True):
            sid, desc = ce._parse_setid(p.read_text(encoding="utf-8"))
            if sid:
                by_setid[sid].append((rtype, p.name, desc))

    for sid, entries in by_setid.items():
        if len(entries) > 1:
            types = [e[0] for e in entries]
            print(f"setid {sid!r} held by {len(entries)} files across types {types}:")
            for rtype, name, desc in entries:
                print(f"  - {rtype}: {name} (desc={desc!r})")
    ```
    Output:
    ```
    check_collisions(root): []
    setid 'topic' held by 2 files across types ['plans', 'walkthroughs']:
      - plans: 20260101-topic-01-aaa111-p.ipd.md (desc='shared topic')
      - walkthroughs: 20260101-topic-01-bbb222-w.walkthrough.md (desc='shared topic')
    ```
    Git status of `agent_workflows/check_engine.py`:
    ```
    $ git status --porcelain agent_workflows/check_engine.py
    ```
    (returned empty, exit 0, confirming module was untouched)
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `_walk_text` after the change, plus output of a one-liner proving `_walk_text()` is byte-identical to its pre-change output (compare against the literal `'# Walkthrough\n\n- Date: 20260101\n\n## Summary\n\nx\n'`) and that the setid form emits `- Set:` inside the metadata region. Paste the passing result of the two collision-related test modules.
  - Observed evidence: PASS. Detailed evidence recorded below:
    `_walk_text` implementation in `tests/test_check_engine.py`:
    ```python
    def _walk_text(id6=None, setid=None):
        idline = f"- Id: {id6}\n" if id6 else ""
        setline = f"- Set: {setid}\n" if setid else ""
        return f"# Walkthrough\n\n- Date: 20260101\n{idline}{setline}\n## Summary\n\nx\n"
    ```
    One-liner verification output:
    ```
    $ python3 -c '
    from tests.test_check_engine import _walk_text
    base = _walk_text()
    expected_literal = "# Walkthrough\n\n- Date: 20260101\n\n## Summary\n\nx\n"
    assert base == expected_literal
    print("Byte-identical check passed: _walk_text() == expected_literal")
    with_setid = _walk_text("def456", setid="topic (shared topic)")
    print("With setid output:\n" + with_setid)
    assert "- Set: topic (shared topic)\n" in with_setid
    assert with_setid.index("- Set:") < with_setid.index("## Summary")
    print("Emits - Set: inside metadata region check passed!")
    '
    Byte-identical check passed: _walk_text() == expected_literal
    With setid output:
    # Walkthrough

    - Date: 20260101
    - Id: def456
    - Set: topic (shared topic)

    ## Summary

    x

    Emits - Set: inside metadata region check passed!
    ```
    Collision-related test modules passing output:
    ```
    $ python3 -m pytest tests/test_check_engine.py tests/test_collision_population_parity.py
    bringing up nodes...
    ........................................                                 [100%]
    40 passed in 7.83s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `rg -n "may not reuse the Set id" .aw/records/walkthroughs/` returning no matches, and paste `rg -n "^- Set:" .aw/records/walkthroughs/` showing all six declarer lines: the FIVE corrected `*closure` descriptives PLUS `18dov-xen40`'s bare `- Set: locksafe`, which must be BYTE-UNCHANGED because it carries no descriptive and no false clause and is deliberately not in `- Scope-Paths:` (F-6). Do not read "all six with the corrected descriptives" as requiring six edits: only five files carry a descriptive to correct. Confirm each edited file's setid token is unchanged by pasting `git diff` for one of the five in full, and paste `git status --porcelain` for `18dov-xen40`'s file showing it EMPTY.
  - Observed evidence: PASS. Detailed evidence recorded below:
    `rg -n "may not reuse the Set id" .aw/records/walkthroughs/`:
    ```
    $ rg -n "may not reuse the Set id" .aw/records/walkthroughs/
    (exit code 1, 0 matches)
    ```
    `rg -n "^- Set:" .aw/records/walkthroughs/`:
    ```
    $ rg -n "^- Set:" .aw/records/walkthroughs/
    .aw/records/walkthroughs/20260917-mnclosure-01-50qiy-cay63-main-is-an-entry-point-and-the-set-shared-nothing.walkthrough.md:9:- Set: mnclosure (this walkthrough's own Set; the plan it documents belongs to `rununify`, referenced above by `Target-Id`; a setid is a shared cross-type topic label, and this walkthrough carries its own Set while `Target-Id` points at the plan)
    .aw/records/walkthroughs/20260917-bpclosure-01-51zow-tud14-build-parser-two-cli-contracts-not-one-with-drift.walkthrough.md:9:- Set: bpclosure (this walkthrough's own Set; the plan it documents belongs to `rununify`, referenced above by `Target-Id`; a setid is a shared cross-type topic label, and this walkthrough carries its own Set while `Target-Id` points at the plan)
    .aw/records/walkthroughs/20260831-locksafe-01-18dov-xen40-one-cross-platform-file-lock-walkthrough.walkthrough.md:6:- Set: locksafe
    .aw/records/walkthroughs/20260917-eiclosure-01-49mop-wos97-execute-item-closure-measured-not-split.walkthrough.md:9:- Set: eiclosure (this walkthrough's own Set; the plan it documents belongs to `rununify`, referenced above by `Target-Id`; a setid is a shared cross-type topic label, and this walkthrough carries its own Set while `Target-Id` points at the plan)
    .aw/records/walkthroughs/20260917-irclosure-01-70fab-viy67-initialize-run-the-line-count-that-hides-the-divergence.walkthrough.md:9:- Set: irclosure (this walkthrough's own Set; the plan it documents belongs to `rununify`, referenced above by `Target-Id`; a setid is a shared cross-type topic label, and this walkthrough carries its own Set while `Target-Id` points at the plan)
    .aw/records/walkthroughs/20260917-rqclosure-01-45kow-reg92-run-queue-closure-measured-and-a-swallowed-run-fatal-error.walkthrough.md:9:- Set: rqclosure (this walkthrough's own Set; the plan it documents belongs to `rununify`, referenced above by `Target-Id`; a setid is a shared cross-type topic label, and this walkthrough carries its own Set while `Target-Id` points at the plan)
    ```
    Full git diff of `20260917-bpclosure-01-51zow-tud14-build-parser-two-cli-contracts-not-one-with-drift.walkthrough.md`:
    ```diff
    diff --git a/.aw/records/walkthroughs/20260917-bpclosure-01-51zow-tud14-build-parser-two-cli-contracts-not-one-with-drift.walkthrough.md b/.aw/records/walkthroughs/20260917-bpclosure-01-51zow-tud14-build-parser-two-cli-contracts-not-one-with-drift.walkthrough.md
    index 5ff7e66b..7193753c 100644
    --- a/.aw/records/walkthroughs/20260917-bpclosure-01-51zow-tud14-build-parser-two-cli-contracts-not-one-with-drift.walkthrough.md
    +++ b/.aw/records/walkthroughs/20260917-bpclosure-01-51zow-tud14-build-parser-two-cli-contracts-not-one-with-drift.walkthrough.md
    @@ -6,7 +6,7 @@
     - Plan: `.aw/records/plans/pending/20260915-rununify-10-52tov-tey49-split-build-parser-into-a-shared-core-and-a-thin-host-hook.ipd.md`
     - Base commit: `4a1bb873`
     - Executed by: opencode/its_direct-pt3-claude-opus-5-1m-us, in lane `aw/lane/52tov-tey49`
    -- Set: bpclosure (this walkthrough's own Set; the plan it documents belongs to `rununify`, referenced above by `Target-Id`, because a walkthrough may not reuse the Set id of another artifact type)
    +- Set: bpclosure (this walkthrough's own Set; the plan it documents belongs to `rununify`, referenced above by `Target-Id`; a setid is a shared cross-type topic label, and this walkthrough carries its own Set while `Target-Id` points at the plan)

     ## What this plan did, and what it did not
    ```
    Git status of `18dov-xen40`:
    ```
    $ git status --porcelain .aw/records/walkthroughs/20260831-locksafe-01-18dov-xen40-one-cross-platform-file-lock-walkthrough.walkthrough.md
    ```
    (returned empty, exit 0, byte-unchanged)
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the new README paragraph, paste the appended `## Workflow history` line from `71wen-key40`, and paste `git diff .aw/records/walkthroughs/20260918-integpath-05-71wen-key40-*.walkthrough.md` proving the diff is ADDITION-ONLY (no `-` lines other than context) so the original narrative is intact. Confirm the appended line names the removed cross-type arm and the true rule, not merely this plan's id6, since the paragraph it supersedes states the reversed rule as current fact (F-11). Paste `aw check all` output and show `check.setid-collision` is 0, which is the bar; the F-8 total of 5 is SUPERSEDED (re-measured as 3 with a different mix, F-12), so report the current total as context rather than comparing to it. Paste the bare `python3 -m pytest` summary line against a baseline re-measured in this lane immediately before the change.
  - Observed evidence: PASS. Detailed evidence recorded below:
    New `.aw/records/walkthroughs/README.md` paragraph:
    ```markdown
    A walkthrough MAY declare `- Set:`. Doing so is not a collision because a setid is a shared cross-type topic label (DECISIONS D153 / spec `53kus-woy60` N1), so a walkthrough and a plan on the same topic legitimately share the token. The programmatic helper (`set_records.write_walkthrough`) does not write the field, so an author adds it by hand when grouping by Set is desired.
    ```
    Appended `## Workflow history` line from `71wen-key40`:
    ```markdown
    ## Workflow history

    - 2026-09-29 note (28muj-xuv20): the cross-type setid collision arm was removed by commit `c6648722`; a setid is a shared cross-type topic label (DECISIONS D153 / spec `53kus-woy60` N1), so the `- Set:` omission this walkthrough explains is no longer necessary (though still permitted, since the field is optional); the paragraphs below are retained as the primary-source record of the pre-fix behavior.
    ```
    Addition-only `git diff` of `71wen-key40`:
    ```diff
    diff --git a/.aw/records/walkthroughs/20260918-integpath-05-71wen-key40-lane-to-main-integration-whole-set-verification-and-residuals.walkthrough.md b/.aw/records/walkthroughs/20260918-integpath-05-71wen-key40-lane-to-main-integration-whole-set-verification-and-residuals.walkthrough.md
    index bb5acba8..187884a2 100644
    --- a/.aw/records/walkthroughs/20260918-integpath-05-71wen-key40-lane-to-main-integration-whole-set-verification-and-residuals.walkthrough.md
    +++ b/.aw/records/walkthroughs/20260918-integpath-05-71wen-key40-lane-to-main-integration-whole-set-verification-and-residuals.walkthrough.md
    @@ -7,6 +7,10 @@
     - Author: opencode its_direct/pt3-claude-opus-5-1m-us
     - Verified at: HEAD `36129255`

    +## Workflow history
    +
    +- 2026-09-29 note (28muj-xuv20): the cross-type setid collision arm was removed by commit `c6648722`; a setid is a shared cross-type topic label (DECISIONS D153 / spec `53kus-woy60` N1), so the `- Set:` omission this walkthrough explains is no longer necessary (though still permitted, since the field is optional); the paragraphs below are retained as the primary-source record of the pre-fix behavior.
    +
     No `- Set:` line is declared here deliberately, and the reason is mechanical rather than stylistic.
     `check.setid-collision` treats a setid as owned by ONE record type, and it skips `executed/` plans as
     retired, so while this Set's plan is still in `pending/` a walkthrough declaring `- Set: integpath`
    ```
    `aw check all` output:
    ```
    AW check all
    ✗ FINDINGS 3 finding(s) detected across 1748 all
    (check.ipd-uncarried-obligation, naming grammar in backlog, check.system-layout-missing; check.setid-collision count is 0)
    ```
    Full pytest suite summary:
    Baseline: `3207 passed, 2 skipped, 3 warnings in 53.80s`
    Post-change: `3207 passed, 2 skipped, 3 warnings in 50.80s`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan requires explicit human approval before execution (`aw ipd set approved <path> --by-human`). Execution follows the repository contract: commit only the paths in `Scope-Paths` through `aw commit`, never `git add -A` and never push; paste actual runner output rather than claiming success. On completion with every `V-*` verified, move the plan to `.aw/records/plans/executed/` through the tooled transition.

THE ONE WAY THIS PLAN CAN DO REAL DAMAGE, stated for the executor because it is the only destructive act anywhere in its instructions: V-01's falsification originally said to restore the cross-type comparison inside `agent_workflows/check_engine.py` and then revert it. DO NOT. That module is outside `- Scope-Paths:` by this plan's own deliberate choice, this is a SHARED CHECKOUT, and two other pending plans (`18kun-wov51`, `76war-xos50`) declare that exact file, so a write-then-revert can race a co-worker's edit and a failed revert would leave the repository's own collision rule mutated while every suite still passed. Obtain the contrast in a scratch probe or an in-process monkeypatch, as the revised V-01 requires, and prove the module is untouched with `git status --porcelain agent_workflows/check_engine.py` returning EMPTY.

REVIEWER, READ THIS FIRST. This plan deliberately does NOT implement either fix backlog `96nad-baw84` proposes, because Step 0 measured the reported defect as already fixed (F-1, F-2) and measured the second proposal as a change to deliberate, spec-deferred behavior (F-3). If that reasoning is accepted, the item graduates to this plan and closes on its evidence. If it is rejected, reject the plan rather than amending it to restore the removed cross-type arm: spec `53kus-woy60` N5 and OQ-01 forbid that arm in both `error` and `info` form, on the measurement that it reported 29 findings on this repository's own tree, every one of them endorsed behavior.

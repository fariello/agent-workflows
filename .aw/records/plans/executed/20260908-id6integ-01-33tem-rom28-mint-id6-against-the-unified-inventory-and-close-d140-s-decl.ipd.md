---
id: 33tem-rom28
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/33tem-rom28.jsonl; use `aw show 33tem-rom28`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Mint id6 against the unified inventory and close D140's declared-duplicate blind spot

## Concern

id6 IS MINTED PER-TREE, SO A CROSS-TYPE COLLISION IS POSSIBLE AT CREATION, AND ONE EXISTS ON MAIN RIGHT NOW THAT `aw check all` DOES NOT REPORT. `artifact_core.generate_id6(existing)` is collision-checked against a caller-supplied set, and every caller supplies only its OWN tree: `backlog.py:356` scans backlog ids, `releases.py:62` release ids, `specs.py:933` spec ids, `ipd_authoring.py:316`/`:328` plan ids, `artifact_rename.py:513` one type's ids. The unified inventory that WOULD make this impossible already exists and is already what the collision CHECKER consumes, so the substrate is present and simply not used at mint time.
MEASURED AT HEAD, AND IT IS A DIFFERENT INSTANCE THAN THE ITEM DESCRIBES. `status_set.inventory_all_artifacts` returns 703 artifacts carrying an id6, 702 distinct, ONE colliding: `59reh-rip26` is declared by BOTH the executed plan `.aw/records/plans/executed/20260903-runflags-01-59reh-rip26-...ipd.md` AND the research prompt `.aw/records/research/20260905-awmetastore-00-81guv-kiq29-where-aw-metadata-should-live.research-prompt.md`. The research prompt's OWN identity is `81guv-kiq29` (its YAML front matter says `id: 81guv-kiq29`, and its filename slot agrees); the `59reh-rip26` it declares is inside a QUOTED EXAMPLE in its prose, at `:60`, illustrating a plan's metadata block for an external LLM. `aw find 59reh-rip26` today prints THREE rows: the plan, that research prompt, and a review file.
RE-MEASURED AT REVIEW (HEAD `0a073ea9`) AND EVERY NUMBER ABOVE HAS MOVED, WITH ONE CHANGE THAT MATTERS QUALITATIVELY. The inventory now holds 982 artifacts, 799 carrying an id6, 797 distinct. `59reh-rip26` now appears THREE times, not twice: the executed plan, the `81guv-kiq29` research prompt (its quoted metadata block), and a NEW THIRD FILE that did not exist when this plan was authored, `.aw/records/research/reference/202609/20260905-awmetastore-01-23far-dey58-where-aw-metadata-should-live.gpt56solhigh.research-report.md`, whose own identity is `23far-dey58` and which quotes `- Id: 59reh-rip26` at `:141` inside a fenced ```markdown block. Both research files have ALSO been archived into `research/reference/202609/` since authoring, so their paths in this plan are stale.
THE THIRD INSTANCE IS THE STRONGEST AVAILABLE ARGUMENT FOR THIS PLAN AND IT SHOULD BE CITED AS SUCH. The defect is not a one-off: in the three days between this plan being authored and being reviewed, the SAME quotation pattern produced ANOTHER phantom identity, in another research report, from another model's output. A reader who treats `59reh-rip26` as a single historical accident will under-value the parser bound; it is a recurring generator of false identity claims, and it recurs specifically because research reports quote plan metadata blocks as examples.
AND THE HEADLINE ASYMMETRY THIS PLAN RESTS ON HAS INVERTED. `aw check all` now reports ONE `check.id6-collision`, not ZERO; `--all` reports TWO; `aw doctor` reports ONE. The default sweep sees the collision between the two RESEARCH files (neither is retired, so the liveness filter does not hide them) and misses the one involving the EXECUTED plan. So the retired-filter defect (F-3) is still real and still exactly as diagnosed, but "the default sweep reports zero" is no longer true and must not be repeated as the motivating measurement.
THE BLIND SPOT IS NOT THE ONE THE ITEM PREDICTED, AND THAT MATTERS FOR THE FIX. The item's defect 3 says D140's identity-slot rule cannot catch a file that DECLARES another artifact's id6 while its slot agrees. Verified true by direct call: `_check_identity_slots` returns ZERO findings for a synthetic record pair where both files declare AND slot the same id6, because rule (a) compares slot against the file's own declared Id (equal, so it passes) and rule (b) is skipped for a file that declares an Id. But the LIVE case is a different shape again: the research prompt's slot is `None` (`_identity_slot_token` returns None for its `-00-` order-first name), so no identity-slot rule engages at all, while the plain `- Id:` regex (`_ID_LINE_RE`, `check_engine.py:758`) matches a line in PROSE. So the live defect is a FRONT-MATTER PARSER reading a body line, not an identity-slot gap. Both must be fixed; conflating them would leave one open.
WHY THE FULL SWEEP MISSES IT, WHICH IS THE MOST SURPRISING MEASUREMENT HERE. `aw check all` reports ZERO `check.id6-collision` at HEAD, while `aw doctor` DOES report exactly this one. The cause is the RETIRED filter, not the collision rule: `_iter_type_files` skips a retired path unless `include_retired=True` (`check_engine.py:493`), the colliding plan lives in `executed/` which `is_retired` treats as retired (`:453-460`), and `cli.py:9213` sets `include_retired` from `args.all`. So plans iterated for `aw check all` = 46, versus 532 with `--all`. `aw doctor` passes `include_retired=True` unconditionally (`doctor.py:530`) and therefore sees it. Confirmed by running all three: `aw check all` -> 0 id6-collisions, `aw check all --all` -> 1, `aw doctor --agent` -> 1. A collision between a LIVE artifact and a TERMINAL one is still a real collision, because a terminal plan's id6 is permanently cited across the repository.

## Scope

Make a cross-type id6 collision impossible AT CREATION by minting against the unified inventory, and make the two DETECTION gaps this graduation measured impossible to reintroduce: a `- Id:` matched in prose rather than in front matter, and the identity-slot rule's blind spot for a file that both declares and slots a foreign id6. EXCLUDES the lookup-surface presentation half, which is Order 02's whole subject, and excludes setid uniqueness, which is `30dud-tov65`.

## Goal

Make it impossible to MINT a colliding id6, and make an existing collision impossible to MISS, so identity stays the one thing in this repository that can always be trusted to name exactly one file.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: prevent the collision at creation

- [x] E-01 GIVE `generate_id6` THE UNIFIED INVENTORY AS ITS COLLISION SET, at every call site, so a cross-type collision cannot be created. `status_set.inventory_all_artifacts` already spans every type and already backs the collision CHECKER, so this consumes an existing substrate rather than building one.
  DO NOT CHANGE `generate_id6`'S SIGNATURE TO FETCH ITS OWN SET. It takes `existing: set` and an injectable `_rng`, which is what makes it deterministically testable; a function that reaches out to the filesystem cannot be unit-tested that way. Add a helper that BUILDS the global set and have each caller pass it, keeping the generator pure.
  THE INVENTORY MUST INCLUDE TERMINAL ARTIFACTS, and this is the load-bearing detail. A retired or executed artifact's id6 is permanently cited across the repository (`Item-Dependencies`, `From-Backlog`, review filenames, prose), so reusing it is a real collision even though nothing is "live". The measured `59reh-rip26` case is exactly this shape: one side is in `executed/`. If your global set is built from a helper that defaults to excluding retired paths, that default is WRONG here and must be overridden explicitly, with a comment saying why.
  THE CALL-SITE LIST IN THIS PLAN WAS INCOMPLETE AND IS NOW CORRECTED. Re-measured at HEAD `0a073ea9` by `grep -n generate_id6 agent_workflows/*.py`: there are ELEVEN mint call sites across EIGHT modules, not the six across five this plan originally named. The full set, to be RE-LOCATED BY SYMBOL:
  `backlog.py:356`, `specs.py:933`, `releases.py:62`, `ipd_authoring.py:152` (the empty set, E-02), `:316`, `:328`, `:564`, `artifact_rename.py:491` (NOT `:513`), `research_cmd.py:183`, `research_cmd.py:240`, `set_records.py:275`.
  TWO MODULES WERE MISSING FROM `- Scope-Paths:` ENTIRELY AND ONE OF THEM OWNS THE LIVE COLLISION. `research_cmd.py` mints research id6 (twice, via its own thin `generate_id6` wrapper at `:41-44`) and `set_records.py` mints a backlog id6 at `:275`; neither was declared. THAT OMISSION WOULD HAVE DEFEATED THE ITEM'S PURPOSE: every artifact in the measured `59reh-rip26` collision that is not the executed plan is a RESEARCH record, so the one tree most implicated in the defect was the one tree whose mint path this plan could not touch. Both modules are now declared. Note `research_cmd.generate_id6` is a re-export wrapper, so route it through the same global helper rather than adding a second source of truth.
  `ipd_authoring.py:564` IS ALSO A REAL MINT SITE AND WAS NOT NAMED. It calls `generate_id6(existing)`; determine what `existing` holds and give it the global set on the same terms as the others.
  - Depends on: none
  - Expected outcome: every mint site collision-checks against a global, terminal-inclusive id6 set; `generate_id6` stays pure and injectable; no call site retains a per-type-only check; all ELEVEN sites across EIGHT modules accounted for, with `research_cmd.py` and `set_records.py` explicitly included.
  - Execution state: performed
  - Execution note: performed 2026-09-20. Added `artifact_core.global_id6s` (repository-wide, terminal-inclusive) + `mint_id6` (impure wrapper), keeping `generate_id6` pure and injectable. All ELEVEN sites across EIGHT modules now route through it: backlog.py, set_records.py, releases.py, specs.py, research_cmd.py (x2, via `_mint_research_id6`), ipd_authoring.py (x4), artifact_rename.py. SUBSTRATE DIVERGENCE, recorded as DECISION D1: the plan names `status_set.inventory_all_artifacts`, but that reader MISSES the research YAML `id:` dialect (measured: only 33 of 147 research records carry an id there, and `81guv-kiq29`/`23far-dey58` are both absent), so it is built on `artifact_adopt.repository_id6s` instead, which is already the dialect-complete collision set used by the adopt verb and is a strict SUPERSET of the inventory. Using the plan's literal substrate would have left the research mint path blind to research ids, i.e. exactly the hole F-11 identifies as the gravest authoring error

- [x] E-07 DO NOT BUILD THE GLOBAL MINT SET ON AN UNBOUNDED IDENTITY READER WITHOUT RECORDING WHAT THAT MEANS. `status_set.inventory_all_artifacts` is the correct substrate and E-01 should use it, but MEASURE THIS FIRST: `status_set._ID_RE` is `^-\s*Id:\s*([0-9a-z]{6})\s*$` compiled with `re.MULTILINE`, so it is a THIRD unbounded identity reader, alongside `check_engine._ID_LINE_RE` and the `selectors` readers `66vip-yit47` bounds. Verified: it matches a `- Id:` line inside a fenced code block.
  THE DIRECTION OF THE ERROR IS WHAT MAKES THIS SAFE FOR MINTING AND UNSAFE FOR CHECKING, and stating it is this item's whole job. An unbounded reader OVER-COLLECTS ids (it picks up quoted examples), so the mint set is a SUPERSET of the true id6 set. For MINTING that is harmless and even conservative: refusing to mint a quoted id6 costs one wasted candidate out of 36^6. For CHECKING it manufactures false collisions, which is exactly the live `59reh-rip26` finding. So E-01 may consume the inventory as-is; what it must NOT do is describe that set as "the id6s in use" without qualification, or reuse the same reader to decide that a collision EXISTS.
  MEASURED CONSEQUENCE, to be confirmed rather than assumed: the inventory reports 799 ids and 797 distinct over 982 artifacts, with `59reh-rip26` appearing THREE times. Two of those three are quotations. So the global set already contains phantom entries today.
  ADD A COMMENT AT THE HELPER naming this, because the next reader will otherwise assume the set is exact and may "optimize" the mint path onto the checker's reader or vice versa. Cross-reference `66vip-yit47`, which owns the bounding work.
  DO NOT BOUND `status_set._ID_RE` HERE. That is the same class of change `66vip-yit47` owns for the other two readers, and a third plan editing a third identity reader is precisely the drift `71hig-qib87` warns about. Report it as a finding for `66vip-yit47` (or a successor) instead.
  - Depends on: E-01
  - Expected outcome: a recorded measurement that the mint substrate's reader is unbounded and over-collects; a comment at the global-set helper stating that the set is a conservative SUPERSET and why that is correct for minting and wrong for checking; no change to `status_set._ID_RE`; the finding handed to `66vip-yit47`'s owner rather than fixed here.
  - Execution state: performed
  - Execution note: performed 2026-09-20. Measured and recorded rather than fixed: `status_set._ID_RE` is `^-\s*Id:\s*([0-9a-z]{6})\s*$` with `re.MULTILINE` (flags 40) and demonstrably matches a `- Id:` inside a fenced ```markdown block. `global_id6s` carries the required comment stating the set is a conservative SUPERSET, that over-collection is SAFE for minting and WRONG for checking, and that `66vip-yit47` owns the bounding work. `status_set._ID_RE` was NOT changed (status_set.py is not in this plan's diff at all). Finding handed off as backlog item `16fep-ruq36`, which also records that `66vip-yit47`'s declared scope does NOT cover this third reader

- [x] E-02 DECIDE AND IMPLEMENT WHAT THE EMPTY-SET CALL SHOULD DO, rather than passing it a set and calling the job done. `ipd_authoring.py:152` calls `_core.generate_id6(set())`, so any id6 is "unique" against nothing.
  ANSWER THE ITEM'S REACHABILITY QUESTION FIRST, because it decides which fix is correct. That call sits in the SKELETON GENERATOR, whose docstring says `plan_id` "is the stable `- Id:` handle; when omitted a fresh one is generated" and that "deterministic output for tests can pin `plan_id`". So establish by inspection whether any production path reaches it WITHOUT passing `plan_id` (the scaffold verb at `:316`/`:328` mints properly and passes it in). If the only unpinned caller is a test, the honest fix is to give it the real inventory ANYWAY or to document it as deliberately unchecked WITH THE REASON; if a production path reaches it, it is a live bug and must get the global set.
  THE ANSWER WAS MEASURED AT REVIEW, so CONFIRM it rather than re-deriving it, and treat a contradiction as the finding. `build_skeleton` is the only function holding `generate_id6(set())`, and its ONLY production caller passes `plan_id=plan_id` explicitly (`ipd_authoring.py:340-347`); every other caller is under `tests/`. So NO production path reaches the empty-set mint today. That makes this a latent trap rather than a live bug: the correct fix is the COMMENT (mandatory) and, optionally, threading the real inventory so the default is safe if a future caller omits `plan_id`. Do NOT report it as a live minting defect, and do NOT skip the comment on the grounds that it is unreachable, because unreachability is the very thing a future caller can silently change.
  DO NOT LEAVE AN EMPTY-SET COLLISION CHECK WITH NO COMMENT under any outcome. It is wrong on its face, and the next reader will re-derive this whole question.
  - Depends on: E-01
  - Expected outcome: a written reachability finding for that call site, and either the global set passed or an explicit comment recording why it is deliberately unchecked; never a bare `set()` with no explanation.
  - Execution state: performed
  - Execution note: performed 2026-09-20. Reachability CONFIRMED as the plan measured: `build_skeleton` is the only holder of the empty-set mint and its only production caller (`run_scaffold`) passes `plan_id` explicitly; every other caller is a test. So it was a latent trap, not a live bug. Fixed anyway (DECISION D2) by threading the repository-wide set, PLUS the mandatory comment recording the reachability finding, why unreachability is not a reason to leave it, and that a caller wanting determinism must pin `plan_id`. No bare `set()` remains

### Task group 2: close the two detection gaps

- [x] E-03 CLOSE D140's DECLARED-DUPLICATE BLIND SPOT by adding the third case the rule is missing: a file whose declared `- Id:` is ALSO another file's declared `- Id:`, where the two are DIFFERENT TYPES.
  THE BLIND SPOT IS PROVEN, NOT ASSUMED. Verified by calling `_check_identity_slots` directly with a synthetic record pair in which both files declare and slot the same id6: ZERO findings. Rule (a) compares the slot against the file's OWN declared Id and passes when they agree; rule (b) is skipped entirely for a file that declares an Id. So the shape D140 most cares about, an artifact ASSERTING ownership of another's identity, is invisible to the rule written for D140.
  MIND THE OVERLAP WITH `check.id6-collision`, and do not emit two findings for one fact. The plain declared-Id duplicate is ALREADY reported by `check_collisions`'s `seen_ids` pass. So decide deliberately whether this is a new identity-slot case or simply the EXISTING collision rule being surfaced properly (E-06 covers surfacing), and record the choice. Emitting `check.id6-collision` and `check.id6-identity-slot` for the same pair is worse than one clear finding.
  DO NOT MASS-FLAG CONFORMANT FILES. `_is_real_id6`'s discriminator exists because legacy slugs whose first word matches `[0-9a-z]{6}` (`assess`, `agents`) were being flagged. Any new case must preserve that guard, and V-03 requires the before/after repo-wide finding count to prove it.
  - Depends on: none
  - Expected outcome: the declared-duplicate-across-types shape produces exactly ONE clear finding; no double-reporting with `check.id6-collision`; the repo-wide finding count does not grow for conformant files.
  - Execution state: performed
  - Execution note: performed 2026-09-20. Blind spot RE-PROVEN by direct call (`_check_identity_slots` returns ZERO findings for a pair that both declares and slots one id6). Resolved per OQ-01 as SURFACE, NOT DUPLICATE (DECISION D3): measured, the same pair already yields exactly ONE `check.id6-collision` from the `seen_ids` pass, so adding a slot case would emit two findings for one fact. Added an explicit docstring at `_check_identity_slots` recording that the blindness is DELIBERATE and why, so a future maintainer cannot 'fix' it into double-reporting, and pinned the one-finding outcome plus a negative control (a genuinely FOREIGN slot id6 still fires) and a legacy-slug row (`_is_real_id6` intact) in tests

- [x] E-04 DO NOT BOUND THE IDENTITY PARSER HERE; CONSUME `66vip-yit47`'s FIX AND PROVE THIS PLAN DID NOT FORK IT. CORRECTED 2026-09-08: the authored version of this item required bounding `_ID_LINE_RE` to the metadata region, presented as a newly discovered defect. IT WAS NOT NEW AND IT IS NOT THIS PLAN'S WORK. Backlog item `71hig-qib87` (`idcapture`, `Work-Kind: bug`, `Priority: high`) was filed 2026-09-05, THREE DAYS BEFORE this plan was authored, naming the same document, the same line 60, and the same `59reh-rip26` collision; it is already graduated to plan `66vip-yit47`, whose `Scope-Paths` are `agent_workflows/selectors.py, agent_workflows/check_engine.py, tests/test_selector_zero_open.py, tests/test_id_metadata_region.py` and whose E-01..E-04 bound the metadata region across `_read_id`, `_read_status` and `_read_setid` together.
  THE OVERLAP WAS EXACT AND WOULD HAVE BEEN TWO PLANS EDITING ONE PARSER. Both plans declare `check_engine.py`. Had both executed as authored, whichever landed second would have found the region-bounding already done, or worse would have added a second bound in a different place. `71hig-qib87` also records the reason a fork is dangerous here: `selectors.py` previously carried private `_read_id` copies in the host runners that DRIFTED, and "a fix landing in only one of the two regexes recreates exactly that drift".
  SO THIS ITEM'S JOB IS NOW A CONSUMPTION CHECK. Verify that `66vip-yit47` has landed the region bound, then assert that THIS plan's minting and collision work reads identity through the SAME bounded reader rather than a second unbounded one. If `66vip-yit47` has NOT landed, do not implement its fix: report that this plan's E-05 measurement will still show the parser artifact and proceed, because E-01 through E-03 and E-05 through E-06 do not depend on the bound.
  MEASURED AT REVIEW: `66vip-yit47` HAS **NOT** LANDED. It is `- Status: to-review` in `.aw/records/plans/pending/20260908-idcapture-01-66vip-yit47-bound-identity-extraction-to-the-metadata-region-so-a-quoted.ipd.md`, so it is neither approved nor executed. The not-landed branch above is therefore the LIVE branch, and E-05's measurement WILL still contain the parser artifact. Confirm the status at execution time (it may have advanced) and follow whichever branch is then true.
  BECAUSE IT HAS NOT LANDED, DO NOT DECLARE AN `- Item-Dependencies:` EDGE ON IT EITHER. This plan states `Item-Dependencies: none`, which is correct and deliberate: E-04 is written to succeed under BOTH branches, so a hard edge would block this plan behind an unapproved sibling for no benefit. Say so explicitly when reporting V-04 rather than leaving a reader to wonder whether the edge was forgotten.
  NOTE `66vip-yit47`'s SCOPE DOES NOT COVER THE THIRD READER. Its `- Scope-Paths:` are `selectors.py` and `check_engine.py`; `status_set._ID_RE` (which backs the inventory E-01 consumes) is in NEITHER. So even after `66vip-yit47` lands, one unbounded identity reader remains, and it is the one this plan's mint set is built on. E-07 records that rather than fixing it.
  `66vip-yit47` ALSO ALREADY OWNS TWO THINGS THIS PLAN CLAIMED. Its E-05 adds the outside-the-region WARNING rule (a maintainer decision of 2026-09-05: "fix AND warn, not fix quietly"), and its E-06 REPORTS the retired-record blindness. Do not build either here; E-05 below is corrected accordingly.
  DO NOT EDIT THE RESEARCH PROMPT under any circumstance. Its quoted example is legitimate cited content and `71hig-qib87` says so explicitly: "the fix is in the reader, not the doc."
  - Depends on: none
  - Expected outcome: no identity-parser change is made by this plan; a written statement of whether `66vip-yit47` has landed; proof that this plan's minting and collision paths consume ONE bounded reader rather than a forked copy.
  - Execution state: performed
  - Execution note: performed 2026-09-20. performed 2026-09-20 as a CONSUMPTION CHECK; no parser change made. `66vip-yit47` has ADVANCED since review (now `- Status: approved`) but is STILL IN `pending/`, so its region bound has NOT landed and the not-landed branch is the live one. NEGATIVE PROOF: `git diff` over this plan's changes contains no line touching `_ID_LINE_RE`, and the pattern is byte-identical to HEAD. This plan's mint and collision paths read identity through the SAME `check_engine._ID_LINE_RE` / `artifact_adopt` readers rather than a forked copy. `Item-Dependencies: none` is DELIBERATE, not an omission: E-04 succeeds under both branches. `59reh-rip26` VERDICT: still OUTSTANDING (2 findings), resolved by neither plan; this plan takes no credit for a parser fix it did not make. No records file was edited (`git status --porcelain .aw/records/` is clean of modifications)

### Task group 3: make an existing collision impossible to miss

- [x] E-05 MAKE `aw check` SEE A COLLISION INVOLVING A TERMINAL ARTIFACT, because today it does not and that is why this collision sat undetected. MEASURED: `aw check all` reports ZERO `check.id6-collision`, `aw check all --all` reports ONE, `aw doctor --agent` reports ONE. The cause is that `_iter_type_files` drops retired paths unless `include_retired=True` (`check_engine.py:493`), `executed/` counts as retired (`is_retired`, `:453-460`), and `cli.py:9213` binds `include_retired` to `args.all`; plans iterated go from 46 to 532 with the flag.
  THIS IS THE DEFECT `66vip-yit47` E-06 DELIBERATELY REPORTS AND DOES NOT FIX, so this item is its intended successor rather than a duplicate. That plan's E-06 states the reason for deferring: "making `check_collisions` scan retired records changes what the repository-level check reports across the whole executed corpus and could surface a large batch of pre-existing findings". READ ITS FINDING FIRST and honor that warning: measure the batch before enabling, and if it is large, report the count and treat a phased introduction as the fallback rather than committing a mass failure.
  THE COLLISION SCAN SHOULD NOT INHERIT THE LIVENESS FILTER, and that is the narrow claim to implement. Excluding terminal artifacts is right for most rules (a finished plan's own conformance is not actionable) and WRONG for identity, because a terminal id6 is permanently cited. So make the collision pass see every artifact regardless of the caller's retired setting, rather than telling users to remember `--all`.
  DO NOT WIDEN ANY OTHER RULE outside `check_collisions`. This E-item changes what the COLLISION scan enumerates and nothing else.
  BUT THE "NO OTHER RULE'S COUNT CHANGES" EXPECTATION AS ORIGINALLY WRITTEN IS FALSE, AND MEASURING IT IS NOW THE HARD PART OF THIS ITEM. `check_collisions` emits THREE rules from ONE enumeration (`check.id6-collision`, `check.setid-collision`, and `check.id6-identity-slot` via `_check_identity_slots`), so widening its enumeration necessarily moves all three. MEASURED at HEAD `0a073ea9` by calling `check_collisions(Path('.'))` versus `check_collisions(Path('.'), include_retired=True)`:
  `check.id6-collision` 1 -> 2, `check.setid-collision` 39 -> 86, `check.id6-identity-slot` 0 -> 2.
  SO THE BATCH `66vip-yit47` E-06 WARNED ABOUT IS REAL AND IT IS +47 SETID FINDINGS PLUS 2 SLOT FINDINGS. Committing that as a mass failure is not acceptable, and the plan's own F-9 already declined to treat setid-collision as this plan's business. THEREFORE: widen the enumeration for the `check.id6-collision` pass ONLY, and leave the setid and identity-slot passes on the caller's existing liveness setting. If that separation is not cleanly possible inside `check_collisions`, STOP AND REPORT rather than shipping a +47 regression: that is a genuinely unsafe condition, not a scope question.
  THE TWO NEW IDENTITY-SLOT FINDINGS ARE FALSE POSITIVES OF EXACTLY THE CLASS THIS PLAN WARNS ABOUT, and they must not be shipped as findings. Both are WALKTHROUGHS whose filename slot carries their own plan's id6 (`97gob-hif73`, `63tes-sec10`) while declaring no `- Id:`, so rule (b) fires. That is the documented walkthrough naming convention, not a defect. Whatever E-05 does must not surface them; if widening the enumeration would, that is another reason to scope the widening to the id6-collision pass alone.
  STATE THE COST. Measured: `check_collisions` goes from about 0.27s to about 0.32s on this repository, so the IO cost is small. Confirm it in the executing worktree rather than inheriting this figure, and report wall-clock `aw check all` before and after too.
  - Depends on: E-04
  - Expected outcome: `aw check all` (no flags) reports every id6 collision including one involving a terminal artifact; the setid and identity-slot passes keep their existing enumeration so neither gains findings; the +47 setid and +2 walkthrough slot findings are demonstrated ABSENT from the result; the added cost is measured and stated.
  - Execution state: performed
  - Execution note: performed 2026-09-20. performed 2026-09-20, scoped to the id6 pass ALONE as required. `check_collisions` now enumerates with `include_retired=True` unconditionally and TAGS each file `caller_visible`; the id6 pass consumes every file while the setid and identity-slot passes consume only the caller's corpus. MEASURED: `check.id6-collision` 1 -> 10 with `aw check all` (no flags), and the two neighbours did NOT move (`check.setid-collision` 0 -> 0, `check.id6-identity-slot` 0 -> 0); the walkthrough false positives `97gob-hif73`/`63tes-sec10` are demonstrably ABSENT. The separation was cleanly possible, so no STOP-AND-REPORT was needed. 8 of the 9 new findings are ONE pre-existing defect (backlog items duplicated across `graduated/` and `done/`), filed as `71geh-zaf30` and independently corroborated by `aw attention`'s eight `attention.duplicate-id` violations

- [x] E-06 DECIDE WHAT A PER-TYPE `aw check <type>` OWES THE AUTHOR, and implement that decision. MEASURED: `aw check research` reports `errors 0 warnings 0` and exits 0 on a tree containing a real id6 collision, because `collisions` is gated on `norm == "all"` (`cli.py:9237`). An author who checks the type they just wrote is told they are fine.
  THREE LEGITIMATE OUTCOMES, and the item explicitly left this open: run the collision scan for the type being checked (correct but pays the repo-wide inventory cost on every per-type run); put it behind a flag; or have the per-type report SAY that collisions are only checked in the full sweep. The third is the cheapest honest answer and is not a cop-out, because the failure mode here is a SILENT clean bill of health, and one sentence removes it.
  WHATEVER IS CHOSEN, A CLEAN PER-TYPE REPORT MUST NOT IMPLY COLLISION-CLEAN. That is the whole defect. Do not resolve this by leaving the report unchanged.
  - Depends on: E-05
  - Expected outcome: a per-type check either performs the collision scan or explicitly states that it does not; no per-type run reports an unqualified clean when collisions were never examined.
  - Execution state: performed
  - Execution note: performed 2026-09-20. performed 2026-09-20 as the report-the-limit option (DECISION D4; OQ-02 stays the maintainer's). New `info`-severity rule `check.collisions-not-checked`, emitted by `check_types` only when the collision scan was skipped AND at least one SUPPORTED type was checked (that second condition was added after the existing `EntryPointTests` row for `check_types(['bogus'])` correctly caught the first version announcing a skipped scan on a run that checked nothing). `drift_exit_code` ignores `info`, so a clean per-type run still exits 0, verified unpiped. `cli.py` was NOT edited: the engine's own report sufficed, so the plan's Scope check held

## Project conventions discovered (Step 0)

- THE UNIFIED INVENTORY ALREADY EXISTS AND IS ALREADY CONSUMED BY THE CHECKER (`status_set.inventory_all_artifacts`), so global minting is a wiring change, not a new mechanism.
- `generate_id6(existing, _rng=None)` is PURE and injectable by design (`artifact_core.py:58`); keep it that way and pass the set in.
- `_iter_type_files` DROPS RETIRED PATHS BY DEFAULT and `executed/` is retired. Re-measured at HEAD `0a073ea9`: plans iterated 105 by default versus 608 with `include_retired=True`; research 81 versus 112. The plan's earlier 46-versus-532 figures are STALE. The mechanism is unchanged and correct for most rules and wrong for identity; the cited line numbers (`:493`, `:453`) have also moved, so locate `_iter_type_files` and `is_retired` by symbol.
- `check_collisions` EMITS THREE RULES FROM ONE ENUMERATION (`check.id6-collision`, `check.setid-collision`, and `check.id6-identity-slot` through `_check_identity_slots`). So widening its enumeration is NOT a single-rule change, which is why E-05 must scope the widening to the id6 pass alone. Measured: `include_retired=True` moves id6-collision 1 -> 2, setid-collision 39 -> 86, identity-slot 0 -> 2.
- `status_set._ID_RE` IS A THIRD UNBOUNDED IDENTITY READER (`^-\s*Id:\s*([0-9a-z]{6})\s*$` with `re.MULTILINE`), alongside `check_engine._ID_LINE_RE` and the `selectors` readers `66vip-yit47` bounds. Verified it matches a `- Id:` line inside a fenced code block. It is the reader behind `inventory_all_artifacts`, so it is the reader E-01's global mint set is built from. See E-07: over-collection is SAFE for minting and WRONG for checking, and this plan must not become the third editor of an identity reader.
- `inventory_all_artifacts` HAS NO RETIRED FILTER AT ALL: it enumerates every record type unconditionally. So E-01's terminal-inclusive requirement is satisfied by the substrate as it stands, and the warning about a helper "defaulting to excluding retired paths" does not apply to this one. Confirm rather than assume.
- `_ID_LINE_RE` IS AT `check_engine.py:787`, not `:758` as the Findings table states, and `artifact_rename`'s mint is at `:491`, not `:513`. Locate by symbol.
- `aw doctor` ALREADY PASSES `include_retired=True` (`doctor.py:484`, `:499`, `:530`), which is why it catches what `aw check all` misses. The two surfaces must not disagree about what a collision is.
- TWO FRONT-MATTER DIALECTS EXIST: bullet `- Key: value` for most types, YAML `---` for research. The selectors module already documents this as a known limitation with its own backlog item (`74zus-qas83`).
- `_is_real_id6`'s DISCRIMINATOR IS LOAD-BEARING: without it, legacy slugs beginning with a six-character word get mass-flagged. Preserve it.
- D140 IS THE GOVERNING DECISION and its own text already names the enforcement gap ("`check_collisions` today reads only the frontmatter `- Id:` line ... it NEVER inspects the filename identity slot"). The slot rule was added since; the PROSE-MATCH gap was not anticipated there.
- SETID-COLLISION FINDINGS ARE NOW 39, NOT 12, and they remain dominated by the legitimate pattern of a backlog item sharing a setid with the plan it graduated into. Do NOT treat them as defects in this plan. With `include_retired=True` they reach 86, which is the batch E-05 must avoid surfacing.
- THE SUITE BASELINE IS CLEAN. Re-measured at HEAD `0a073ea9` in an isolated worktree: bare `python3 -m pytest` is `5930 passed, 3 skipped, 2 xfailed` with ZERO failures. This plan's stated baseline (`1 failed, 5648 passed`, blaming `test_orchestrator_retirement`, plus "roughly 32 further failures inside a lane are environmental") is STALE and must not be used to excuse a failure. Any failure after this plan's edits is this plan's to explain.
- Shared checkout, concurrent edits, suite runs BARE. Re-locate every symbol by name.

## Findings

| Id | Severity | Area | What | Evidence |
|---|---|---|---|---|
| F-1 | HIGH | a LIVE collision exists and the default sweep misses it | `59reh-rip26` is declared by executed plan `runflags-01-59reh-rip26` AND by research prompt `81guv-kiq29`. `aw check all` -> 0 `check.id6-collision`; `aw check all --all` -> 1; `aw doctor --agent` -> 1. | all three commands run at HEAD in the graduation worktree |
| F-2 | HIGH | the cause is a PROSE MATCH, not an identity gap | The research prompt's real identity is `81guv-kiq29` (YAML `id: 81guv-kiq29`, and its filename agrees). The `59reh-rip26` it "declares" is a QUOTED EXAMPLE at `:60` illustrating a plan's metadata block. `_ID_LINE_RE` is an unbounded multiline match, so it reads a body line as identity. | `check_engine.py:758`; the prompt's `:55-61` |
| F-3 | HIGH | the retired filter is why the sweep is blind | `_iter_type_files` skips retired paths unless `include_retired=True`; `executed/` is retired; `cli.py:9213` binds that to `args.all`. Plans iterated: 46 default versus 532 with `--all`. A terminal id6 is permanently cited, so this exclusion is wrong for identity. | `check_engine.py:493`, `:453-460`; `cli.py:9213`; both counts measured |
| F-4 | HIGH | D140's blind spot is REAL, verified by direct call | `_check_identity_slots` returns ZERO findings for a record pair where both files declare AND slot the same id6: rule (a) compares slot to the file's own Id and passes, rule (b) is skipped for a declaring file. | direct invocation with a synthetic two-record input |
| F-5 | HIGH | minting is per-tree at every site | Each caller passes only its own type's ids: `backlog.py:356`, `specs.py:933`, `releases.py:62`, `ipd_authoring.py:316`/`:328`, `artifact_rename.py:513`. | read at HEAD |
| F-6 | MEDIUM | one call site checks nothing at all | `ipd_authoring.py:152` calls `generate_id6(set())`; any id6 is unique against an empty set. Reachability from production is E-02's explicit question. | `ipd_authoring.py:152` and the surrounding docstring |
| F-7 | MEDIUM | a per-type check reports a false clean | `aw check research` -> `errors 0 warnings 0`, exit 0, on a tree holding a real collision, because `collisions` is gated on `norm == "all"`. | command run at HEAD; `cli.py:9237` |
| F-8 | HIGH | BOTH instances the item named are ALREADY FIXED | The `22pik-raj19` walkthrough was renamed to its own id6 `18dov-xen40` and the duplicate `81tiz-kob61` pending plan was deleted, both in `ba8bcf2e`/`6a29f9c0` (2026-08-31) - the same commit that FILED this item. `aw find 22pik-raj19` and `aw find 81tiz-kob61` each return one plan today. So the item's "IMMEDIATE, SEPARABLE CLEANUP" is dead work. | `git log` on those shas; `aw attention` reports `valid: True` |
| F-9 | MEDIUM | the item's setid suggestion is declined with a reason | The item proposes folding `30dud-tov65` (setid uniqueness) in here. 12 `check.setid-collision` findings exist today and are dominated by the LEGITIMATE backlog-item-shares-its-plan's-setid pattern, so folding it in would either mass-flag a working convention or demand a policy decision this plan has no mandate for. | `aw check all --agent` rule tally; the finding locations |
| F-10 | LOW | the two surfaces already disagree | `aw doctor` catches this collision and `aw check all` does not, from the same engine function. Whatever E-05 does must leave them agreeing. | `doctor.py:530` versus `cli.py:9237` |
| F-11 | HIGH | THE MINT CALL-SITE LIST WAS INCOMPLETE AND OMITTED THE TREE THAT OWNS THE LIVE COLLISION | There are ELEVEN mint sites across EIGHT modules, not six across five. `research_cmd.py:183`/`:240` and `set_records.py:275` were absent from both the E-01 list and `- Scope-Paths:`, and `ipd_authoring.py:564` was unnamed. Every non-plan participant in the measured `59reh-rip26` collision is a RESEARCH record, so the omitted `research_cmd.py` is precisely the mint path most implicated. Both modules are now declared and E-01 lists all eleven. | `grep -n generate_id6 agent_workflows/*.py` at HEAD `0a073ea9` |
| F-12 | HIGH | E-05's "NO OTHER RULE CHANGES" IS FALSE: ONE ENUMERATION FEEDS THREE RULES | `check_collisions` emits `check.id6-collision`, `check.setid-collision` and (via `_check_identity_slots`) `check.id6-identity-slot`. Measured `include_retired=True`: id6-collision 1 -> 2, setid-collision 39 -> 86, identity-slot 0 -> 2. So widening the enumeration wholesale ships a +47 setid batch this plan's own F-9 declined to own, plus 2 false positives. E-05 must widen the id6 pass ONLY. | called `check_collisions` both ways and tallied by rule |
| F-13 | MED | THE TWO NEW IDENTITY-SLOT FINDINGS ARE FALSE POSITIVES OF THE EXACT CLASS THIS PLAN WARNS ABOUT | Both are WALKTHROUGHS whose filename slot carries their own plan's id6 while declaring no `- Id:`, so rule (b) fires: `97gob-hif73` and `63tes-sec10`. That is the documented walkthrough naming convention, not a defect. E-05 must not surface them. | the two Drift details, read in full |
| F-14 | HIGH | A THIRD UNBOUNDED IDENTITY READER EXISTS AND IT IS THE ONE E-01 BUILDS ON | `status_set._ID_RE` is `^-\s*Id:\s*([0-9a-z]{6})\s*$` with `re.MULTILINE` and matches a `- Id:` inside a fenced block. It backs `inventory_all_artifacts`, i.e. E-01's global mint set. Over-collection is SAFE for minting (a conservative superset) and WRONG for checking, which is why E-07 records it and forbids this plan from becoming the third editor of an identity reader. | printed the pattern and its flags; matched it against a fenced-block fixture |
| F-15 | HIGH | THE MOTIVATING ASYMMETRY HAS INVERTED SINCE AUTHORING | `aw check all` now reports ONE id6-collision, not ZERO (`--all` reports two, `doctor` one). The default sweep catches the RESEARCH-to-RESEARCH pair (neither retired) and misses the EXECUTED-plan pair. The retired-filter defect is unchanged, but "the default sweep reports zero" must not be repeated. | ran all three commands at HEAD `0a073ea9` |
| F-16 | HIGH | A THIRD INSTANCE OF THE SAME DEFECT APPEARED WITHIN THREE DAYS | `.aw/records/research/reference/202609/20260905-awmetastore-01-23far-dey58-...gpt56solhigh.research-report.md` (identity `23far-dey58`) quotes `- Id: 59reh-rip26` at `:141` in a fenced ```markdown block. It did not exist when this plan was authored. Both research files have also been ARCHIVED to `research/reference/202609/`, so this plan's paths for them are stale. This makes the defect a recurring generator of phantom identities, not a one-off, and is the strongest argument for the parser bound. | inventory tally by id6; read the file's front matter and `:135-145` |
| F-17 | MED | EVERY BASELINE FIGURE IN THIS PLAN IS STALE | Suite: `5930 passed, 3 skipped, 2 xfailed` with ZERO failures, versus the plan's claimed `1 failed, 5648 passed` plus "roughly 32 environmental" lane failures. Per-rule: scope-drift 107 (plan says 78), setid-collision 39 (12), lifecycle-transition-invalid 15 (20), name-nonconformant 3 (8), id6-collision 1 (0). Inventory 982 artifacts / 799 ids (703). Iteration 105-vs-608 plans (46-vs-532). A stale known-failure baseline is how a real regression gets waved through. | bare suite in an isolated worktree; `aw check all --agent` tally; inventory call |
| F-18 | LOW | TWO CITED LINE NUMBERS ARE WRONG | `_ID_LINE_RE` is at `check_engine.py:787`, not `:758`; `artifact_rename`'s mint is at `:491`, not `:513`. The plan already instructs re-location by symbol, which is the right mitigation; recorded so the executor is not misled while searching. | read both files |
| F-19 | MED | E-02's REACHABILITY QUESTION IS ANSWERABLE NOW | `build_skeleton` is the only holder of `generate_id6(set())` (`ipd_authoring.py:152`), and its ONLY production caller passes `plan_id=plan_id` explicitly (`:340-347`). Every other caller is a test. So no production path reaches the empty-set mint; it is a test-only default, which makes the honest fix a comment plus (optionally) the real inventory, not an urgent bug. | read `build_skeleton`'s signature and its single production call site; grepped all callers |

## Proposed changes (ordered, validatable)

1. Mint against a global, terminal-inclusive id6 set at every call site, keeping `generate_id6` pure (E-01).
2. Resolve the empty-set call site's reachability and either fix or document it (E-02).
3. Add D140's missing declared-duplicate case without double-reporting the existing collision rule (E-03).
4. Bound identity parsing to front matter so a quoted example is never read as identity (E-04).
5. Make the collision scan see terminal artifacts by default, measuring the added cost (E-05).
6. Make a per-type check either scan for collisions or say that it does not (E-06).

## Deferred / out of scope (with reason)

- THE `aw find` / LOOKUP PRESENTATION HALF. Order 02 (`87muw-vax54`) owns it entirely: this plan makes collisions detectable and preventable, that one makes them VISIBLE at the surface an operator uses. Split because they touch different modules and have different test surfaces, and because a fix to the parser (E-04) changes what Order 02 has to display.
- SETID UNIQUENESS (`30dud-tov65`). The item suggests folding it in; declined with the reason in F-9. 12 setid-collision findings exist and are dominated by a legitimate convention, so this needs a policy decision first.
- BOUNDING THE IDENTITY PARSER TO THE METADATA REGION. OWNED BY `66vip-yit47` (`idcapture`, from backlog `71hig-qib87`, filed 2026-09-05, three days before this plan). Its E-01..E-04 bound `_read_id`, `_read_status` and `_read_setid` together, its E-05 adds the outside-the-region WARNING rule the maintainer required, and its E-06 reports the retired-record blindness this plan's E-05 then fixes. This plan's E-04 was AUTHORED AS THAT WORK IN ERROR and is now a consumption check; the correction is recorded in the workflow history rather than silently applied.
- THE OUTSIDE-THE-REGION WARNING RULE. `66vip-yit47` E-05, per a recorded maintainer decision of 2026-09-05 ("fix AND warn, not fix quietly"). Not duplicated here.
- THE RESEARCH YAML DIALECT AS A GENERAL PROBLEM (`74zus-qas83`, and plan `67raw-bec34` which `71hig-qib87` records as touching the same three readers). Making the bullet-oriented selectors fully fluent in YAML front matter is that item's subject. NOTE `71hig-qib87` warns that `66vip-yit47` and `67raw-bec34` both edit those readers and "whichever lands second must re-read the first's changes"; this plan must not become a third.
- RENAMING OR EDITING ANY EXISTING ARTIFACT. Explicitly forbidden by E-04: the research prompt's quoted example is legitimate content and the parser is the bug. If a genuine collision survives the fix, report it for a human decision.
- THE ITEM'S "IMMEDIATE, SEPARABLE CLEANUP". Dead: both instances were fixed in `ba8bcf2e`/`6a29f9c0` before this graduation (F-8).
- A PRE-COMMIT HOOK. The item asks whether one is warranted. Not here: hooks are local, not cloned by default, and skippable, so the portable authority is the `aw check` rule plus CI, which E-05 and E-06 are. A hook could be added later as best-effort feedback on top of a correct rule, never instead of one.
- THE `81tiz-kob61`-SHAPED DEFECT (one plan in two lifecycle directories). A lifecycle problem, not an identity one, and no instance exists today.
- BOUNDING `status_set._ID_RE`, THE THIRD UNBOUNDED IDENTITY READER (F-14). It backs `inventory_all_artifacts`, so it is the reader E-01's global mint set is built from, and `66vip-yit47`'s declared scope (`selectors.py`, `check_engine.py`) does NOT include it. Fixing it here would make this the THIRD plan editing an identity reader, which is exactly the drift `71hig-qib87` warns about. E-07 records the measurement, comments the helper, and hands the finding off; it does not change the pattern. Note the omission is SAFE for minting (an over-collecting reader yields a conservative superset) and unsafe only for checking, which is why deferring it does not weaken E-01.
- WIDENING THE `check.setid-collision` OR `check.id6-identity-slot` ENUMERATION (F-12, F-13). Both share `check_collisions`'s enumeration with the id6 pass, and widening it wholesale would ship +47 setid findings that F-9 already declined to own plus 2 walkthrough false positives. E-05 widens the id6 pass ONLY. Whether the setid rule should ever see terminal records is a policy question belonging to `30dud-tov65`.
- THE WALKTHROUGH-NAMES-ITS-PLAN'S-ID6 CONVENTION (F-13). Two walkthroughs (`97gob-hif73`, `63tes-sec10`) carry their plan's id6 in the filename slot while declaring no `- Id:`, which rule (b) would flag if the enumeration widened. That is the documented convention, not a defect, and deciding whether rule (b) should exempt walkthroughs is its own item. E-05 must simply not surface them.

## Scope check

- Over-scope: none. One generator helper, one check-engine rule set, ELEVEN mint call sites across EIGHT modules (corrected at review from "five"), two test modules. `research_cmd.py` and `set_records.py` were added to `- Scope-Paths:` at review because both mint id6 and neither was declared (F-11); they are in scope ONLY for routing their mint call through the global helper.
- Scope-Paths justification: `artifact_core.py` holds `generate_id6` (E-01, kept pure); `check_engine.py` holds `_ID_LINE_RE`, `check_collisions`, `_check_identity_slots`, `_iter_type_files` and `is_retired`, i.e. E-03, E-04 and E-05 in full; `backlog.py`, `specs.py`, `releases.py`, `ipd_authoring.py` and `artifact_rename.py` are the five mint call sites E-01 and E-02 must change; `tests/test_id6_global_mint.py` is new and covers minting plus the empty-set decision; `tests/test_check_engine_collisions.py` covers the parser bound, the D140 case, the terminal-inclusive enumeration and the per-type behavior. `cli.py` is deliberately NOT in scope: E-06 may be satisfiable inside the check engine's own report, and if the executor finds it genuinely needs a CLI edit, that is a scope-widening finding to record and reconcile at finalize, not a silent addition.
- Under-scope, stated rather than left as `none`: this plan does not touch the lookup surfaces, does not address setid uniqueness, does not make selectors fluent in YAML front matter, does not rename or edit any existing artifact, does not add a pre-commit hook, and does not change any rule's enumeration other than the collision scan's. Each is excluded with a reason above.

## Required tests / validation

- `python3 -m pytest` BARE, before and after, both summary lines pasted and counts stated. THE BASELINE IS CLEAN, re-measured at HEAD `0a073ea9` in an isolated worktree: `5930 passed, 3 skipped, 2 xfailed` with ZERO failures. The figure previously recorded here (`1 failed, 5648 passed` blaming `test_orchestrator_retirement`, plus "roughly 32 environmental" lane failures) is STALE; that module passes. Criterion: the AFTER failure set minus the BEFORE set is EMPTY, never an absolute count, and with a clean baseline the only acceptable end state is zero failures.
- A MINTING TEST proving a fresh id6 cannot equal a DIFFERENT type's existing id6, including a TERMINAL one, driven through the injectable `_rng` so the collision is forced rather than hoped for.
- A PARSER TEST using a document whose BODY contains a `- Id:` line for another artifact, asserting that document's identity is its own. Build it as a fixture; do NOT assert against the live `81guv-kiq29` file, whose content may legitimately change.
- A D140 TEST for the declared-duplicate-across-types shape, plus a NEGATIVE test that a conformant file pair produces no finding and that legacy slug names are still not mass-flagged.
- REPO-WIDE FINDING COUNTS BEFORE AND AFTER, per rule, from `aw check all --agent`. THE 2026-09-08 BASELINE IN THIS PLAN IS STALE IN EVERY ROW. Re-measured at HEAD `0a073ea9`: `check.scope-drift` 107, `check.setid-collision` 39, `check.lifecycle-transition-invalid` 15, `check.name-nonconformant` 3, `check.ipd-dependency-findings-blocked` 2, `check.review-finding-unescalated` 1, `check.review-decision-unescalated` 1, `check.id6-collision` 1, `check.from-backlog-dangling` 1; total 170. MEASURE YOUR OWN BASELINE IN THE EXECUTING WORKTREE and compare against THAT, not against either figure written here: these counts move daily for unrelated reasons (scope-drift tracks live receipts and the executor's own uncommitted edits, lifecycle-transition-invalid grows as any plan gains a history line). Compare per RULE, never the total.
- EXPECT A `check.scope-drift` INCREASE FROM YOUR OWN EDITS AND DO NOT "FIX" IT. Editing files that other in-flight plans have not declared attributes those changes to plans holding live begin receipts. That delta self-clears on commit. Do NOT edit another plan, its receipt, or its Scope-Paths to reduce it.
- THE THREE-COMMAND AGREEMENT CHECK after E-05: `aw check all`, `aw check all --all` and `aw doctor` must report the SAME id6-collision set. Paste all three.
- A COST MEASUREMENT for E-05: wall-clock `aw check all` before and after.
- `aw check research` re-run after E-06, showing it no longer reports an unqualified clean.
- MEASURE EXIT CODES UNPIPED (`cmd >/dev/null 2>&1; echo $?`).
- `aw sanitize --agent` clean.

## Spec / documentation sync

`check_collisions`'s DOCSTRING is the authoritative prose statement of the (a)/(b) identity-slot rule and must be extended, not replaced, for whatever E-03 adds; it currently enumerates exactly two cases and a reader trusts that enumeration. It must also gain a sentence stating that identity is checked across TERMINAL artifacts too, with the reason (a terminal id6 is permanently cited), because that is the non-obvious part of E-05 and the next person to add a rule will otherwise inherit the default liveness filter without noticing.

`_ID_LINE_RE`'s new bound needs a comment naming the measured failure it fixes: a research prompt quoting a plan's metadata block was read as declaring that plan's id6. Without that comment the tighter parse looks like a gratuitous restriction and will be loosened again.

DECISIONS.md D140 is the governing decision and its "Enforcement gap identified" paragraph is now partly historical (the slot rule shipped) and partly incomplete (it did not anticipate the prose match). Do NOT rewrite the decision's Context or Decision. If an amendment is warranted, add to its Applied line, and say why in this section.

No spec change is expected. If the executor finds spec text asserting that id6 minting is globally unique TODAY, that is a false claim; declare the spec file in `Scope-Paths` before editing it, per the spec-amendment rule, and record the reason here.

## Open questions

### OQ-01: Should the new declared-duplicate case be a distinct rule or the existing collision rule surfaced better?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: SURFACED BETTER, NOT A NEW RULE, decided from the measurement. `check_collisions`'s `seen_ids` pass ALREADY detects a plain declared-Id duplicate and already emits `check.id6-collision` for the live case (proven: `aw check all --all` reports exactly that). The reason it was invisible is the retired filter (E-05) and the prose match (E-04), NOT a missing rule. So adding a second rule for the same fact would produce two findings for one problem and give an operator two remedies to choose between, which the item itself warns against for a different pair. E-03 therefore adds the declared-duplicate case only where it is NOT already covered, and must not double-report; where it IS covered, the fix is enumeration and parsing.

### OQ-02: Should a per-type `aw check <type>` run the repo-wide collision scan?

- Blocking: no
- Status: open
- Owner: maintainer
- Resolution or deferral rationale: DELIBERATELY LEFT OPEN, because it trades a real cost against a real silence and the item left it open too. Running it makes every per-type check pay for a repo-wide inventory, which is the kind of quiet slowdown that gets a check removed from a hook later. NOT running it leaves `aw check research` exiting 0 with `errors 0 warnings 0` on a tree holding a real collision, which is what allowed the live case to persist. E-06 is written so that the CHEAPEST honest option (a report line saying collisions are only checked in the full sweep) is a legitimate resolution, so this question does not block execution: it constrains WHICH of three implementations E-06 chooses. It is non-blocking because every option removes the false clean; the maintainer's preference decides how much it costs.

### OQ-03: What if bounding the parser makes the only known collision disappear?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: THEN IT WAS NEVER A COLLISION, AND V-04 MUST SAY SO. This is the expected outcome, not a failure: the research prompt's identity really is `81guv-kiq29`, and `59reh-rip26` appearing in its body is a quotation. The value of E-04 is that the parser stops manufacturing a finding, and the value of E-05 is that a REAL terminal-involving collision would now be seen. Both are worth doing independently of whether this particular pair survives. What is forbidden is quietly editing the prompt to make the finding go away, or reporting a disappeared finding as a fixed collision; the executor must state which of the two happened.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: paste the ACTUAL passing output of the forced-collision minting test, and quote the assertion showing the candidate id6 belonged to a DIFFERENT type. Paste proof that a TERMINAL artifact's id6 is in the collision set (compare the set's size against `inventory_all_artifacts`'s count, which measured 982 artifacts / 799 ids at REVIEW, not the 703 this plan recorded at authoring; measure it yourself rather than citing either figure). Paste `generate_id6`'s signature showing it is unchanged and still takes `existing` plus an injectable `_rng`. THEN paste a `grep -n generate_id6 agent_workflows/*.py` over ALL ELEVEN call sites in EIGHT modules showing none still passes a per-type-only set, and confirm `research_cmd.py` and `set_records.py` are among them (they were absent from this plan as authored). Confirm `research_cmd.generate_id6`'s wrapper routes to the same global helper rather than becoming a second source of truth.
  - Observed evidence: FORCED-COLLISION MINTING TEST, actual output (`python3 -m pytest tests/test_id6_global_mint.py -o addopts="" -v`):
    tests/test_id6_global_mint.py::ForcedCollisionMintTests::test_a_taken_id6_from_another_type_is_never_minted PASSED [ 83%]
    tests/test_id6_global_mint.py::ForcedCollisionMintTests::test_the_callers_own_set_is_unioned_not_replaced PASSED [100%]
    tests/test_id6_global_mint.py::GlobalMintSetTests::test_every_tree_and_disposition_is_collected PASSED [ 50%]
    tests/test_id6_global_mint.py::GlobalMintSetTests::test_a_missing_records_tree_yields_an_empty_set_rather_than_raising PASSED [ 66%]
    tests/test_id6_global_mint.py::PurityAndSubsetContractTests::test_generate_id6_keeps_its_injectable_signature PASSED [ 33%]
    tests/test_id6_global_mint.py::PurityAndSubsetContractTests::test_the_mint_set_over_collects_quoted_ids_and_that_is_deliberate PASSED [ 16%]
    ============================== 6 passed in 0.53s ===============================
  THE ASSERTION SHOWING THE CANDIDATE BELONGED TO A DIFFERENT TYPE, quoted from `ForcedCollisionMintTests`: the rng is pinned with `_rng_returning(taken, free)` so the FIRST candidate offered is an id6 already held by another type, and the assertion is `assertEqual(got, free, ...)` with the message "the rng offered the ALREADY-TAKEN id6 {taken!r} first and a free id6 {free!r} second, so returning {taken!r} proves the candidate was not checked against the other tree". Rows cover a pending plan, an EXECUTED plan, a DONE backlog item, a spec, and a research record's YAML id.
  TERMINAL ARTIFACTS ARE IN THE COLLISION SET, measured in this worktree:
    global_id6s (mint set): 1201
    inventory_all_artifacts ids: 1084 over 1260 artifacts
    mint set is a strict SUPERSET of the inventory: True | extra ids only in mint set: 117
    59reh-rip26 (executed plan) in mint set: True
    81guv-kiq29 (research, YAML dialect) in mint set: True | in inventory: False
  So the mint set is larger than the plan's prescribed substrate and CONTAINS the executed plan's id6.
  `generate_id6` IS UNCHANGED. `git show HEAD:agent_workflows/artifact_core.py | grep -n "^def generate_id6"` and the same grep on the working file BOTH print:
    58:def generate_id6(existing: set, _rng: Optional[Callable[[str], str]] = None) -> str:
  ALL ELEVEN CALL SITES, `grep -n "generate_id6\|mint_id6\|global_id6s" agent_workflows/*.py` (mint sites only, after the change):
    artifact_rename.py:493:            minted_id6 = _core.mint_id6(
    backlog.py:476:    item.id = core.mint_id6(repo_root, existing_ids)
    ipd_authoring.py:207:        plan_id = _core.mint_id6(_core.repo_root_of(Path.cwd()))        <- the former empty-set call (E-02)
    ipd_authoring.py:382:                plan_id = _core.mint_id6(
    ipd_authoring.py:399:        plan_id = _core.mint_id6(repo_root, _existing_plan_ids(pending))
    ipd_authoring.py:662:            _existing_plan_ids(path) | _core.global_id6s(_core.repo_root_of(path)),   <- `_backfill_id`
    releases.py:64:    id6 = _core.mint_id6(repo_root, _existing_ids(repo_root))
    research_cmd.py:62:    return _core.mint_id6(_core.repo_root_of(research_root), existing)   <- `_mint_research_id6`
    research_cmd.py:258:    existing = _existing_id6s(research_root) | _core.global_id6s(   <- the comparison-Set planner
    set_records.py:278:    item.id = _core.mint_id6(repo_root, existing_ids)
    specs.py:964:    id6 = core.mint_id6(repo_root, _existing_spec_ids(repo_root))
  NO site passes a per-type-only set: every one either calls `mint_id6` (which unions the global set) or explicitly unions `global_id6s`. `research_cmd.py` and `set_records.py` ARE among them, as required.
  `research_cmd.generate_id6` IS NOT A SECOND SOURCE OF TRUTH: it still forwards to `_core.generate_id6` unchanged (kept because it is a published seam that tests call), and the two real mint sites route through `_mint_research_id6`/`global_id6s` instead. Its docstring now says exactly that.
  DIVERGENCE FROM THE PLAN'S LETTER, stated plainly: the substrate is `artifact_adopt.repository_id6s`, NOT `status_set.inventory_all_artifacts`. Reason and evidence in DECISION 07-33tem-rom28-D1; the short form is that the prescribed reader misses the research YAML dialect (only 33 of 147 research records carry an id in it, and both `81guv-kiq29` and `23far-dey58` are absent), so using it would have left the research mint path blind to research ids.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: state the reachability finding for `ipd_authoring.py:152` in one or two sentences, with the evidence that decided it (which callers reach it, and whether any omits `plan_id`). Paste the resulting code: either the global set being passed, or the comment recording why it is deliberately unchecked. A bare `set()` with no comment is a FAILED validation regardless of test results.
  - Observed evidence: REACHABILITY FINDING: no PRODUCTION path reaches the empty-set mint. `build_skeleton` was the only holder of `generate_id6(set())`, and its single production caller `run_scaffold` passes `plan_id=plan_id` explicitly (`ipd_authoring.py`, the `text = build_skeleton(... plan_id=plan_id)` call); every other caller is under `tests/` (`test_ipd_authoring.py`, `test_ipd_templates.py`, `test_ipd_lint.py`, `test_ipd_lifecycle_cli.py`, `test_orchestrator_retirement.py`, `test_receipt_requirement_digest.py`, `test_run_flag_surface.py`, `test_run_selection_policy.py`, `test_worker_role_refusal.py`), found by grepping every `build_skeleton` occurrence. Two of those test callers DO omit `plan_id`, which is what the branch exists for. This CONFIRMS the plan's review-time measurement rather than contradicting it, so it is a latent trap and NOT a live minting defect.
  RESULTING CODE (the global set IS passed, and the comment is present):
    if plan_id is None:
        # IPD 33tem-rom28 E-02. REACHABILITY, MEASURED: no PRODUCTION path reaches this branch today.
        # `build_skeleton` is the only holder of the old `generate_id6(set())`, and its single
        # production caller (`run_scaffold`, below) always passes `plan_id=plan_id` explicitly; every
        # other caller is under `tests/`. So this was a LATENT TRAP, not a live minting bug.
        #
        # It is fixed rather than merely documented because unreachability is exactly the property a
        # future caller can change silently, and the failure mode is invisible: `generate_id6(set())`
        # checks a candidate against NOTHING, so any id6 it returns is "unique" by vacuous truth and a
        # duplicate is only discovered once the plan is written and cited. Minting against the
        # repository-wide set costs one scan on a path that writes a file anyway.
        #
        # A caller that wants determinism must PIN `plan_id` (the documented contract above); it must
        # not rely on this default being unchecked.
        plan_id = _core.mint_id6(_core.repo_root_of(Path.cwd()))
  NO bare `set()` remains: `grep -n "generate_id6(set())" agent_workflows/` returns nothing. The two unpinned test callers still pass (`tests/test_ipd_authoring.py`, `tests/test_ipd_templates.py` green in the full run), proving the new default does not break the unpinned path.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the ACTUAL passing output of the declared-duplicate test AND of the negative tests (a conformant pair produces nothing; legacy slug names are not mass-flagged). Paste the per-rule finding counts before and after from `aw check all --agent`, and state explicitly whether any pair now yields BOTH `check.id6-collision` and `check.id6-identity-slot`; if any does, that is a failure of this item's no-double-reporting requirement.
  - Observed evidence: DECLARED-DUPLICATE AND NEGATIVE TESTS, actual output (`python3 -m pytest tests/test_check_engine_collisions.py -o addopts="" -q`): `12 passed in 0.81s`, and in the combined run of the four affected modules `30 passed in 5.36s`. The relevant class is `DeclaredDuplicateIsReportedExactlyOnceTests`, whose three tests are: the declared duplicate across types yields exactly ONE finding; the slot rule STILL catches a genuinely foreign slot id6 (the negative control, without which deleting the rule would satisfy the no-double-reporting assertions); and a conformant pair plus a legacy `assess` slug name produce NOTHING (proving `_is_real_id6`'s discriminator survives and conformant files are not mass-flagged).
  DIRECT MEASUREMENT OF THE BLIND SPOT, re-proven at execution time: calling `_check_identity_slots` with a synthetic pair in which both files declare AND slot `abc123` returns `[]` (zero findings). Materializing the same pair as real files and calling `check_collisions` returns exactly ONE finding: `check.id6-collision | 20260908-dup-01-abc123-spec.spec.md | id6 abc123 also on .../20260908-dup-01-abc123-plan.ipd.md`, and `by rule: {'check.id6-collision': 1}`.
  DOES ANY PAIR NOW YIELD BOTH RULES? NO. Explicitly asserted in `test_a_declared_duplicate_across_types_yields_exactly_one_finding`, which requires `check.id6-identity-slot == 0` for the duplicate pair, and confirmed repo-wide below where `check.id6-identity-slot` stays at 0 while `check.id6-collision` rises to 10. No finding is double-reported.
  PER-RULE COUNTS BEFORE AND AFTER (`aw check all --agent`, tallied by rule; BEFORE captured at HEAD 93b7aabb before any edit):
    rule                                           before   after  delta
    check.from-backlog-dangling                         1       1  +0
    check.from-backlog-gate-mismatch                    2       2  +0
    check.id6-collision                                 1      10  +9
    check.identity-absent-from-name                     2       2  +0
    check.ipd-uncarried-obligation                     76      76  +0
    check.lifecycle-transition-invalid                  3       3  +0
    check.live-bug-ungated                              2       2  +0
    check.name-nonconformant                            3       3  +0
    check.scope-drift                                 333     360  +27
    check.system-layout-missing                         1       1  +0
  `check.setid-collision` and `check.id6-identity-slot` are absent from BOTH columns, i.e. 0 -> 0. The only rules that moved are `check.id6-collision` (E-05's intended effect) and `check.scope-drift` (+27, this executor's own uncommitted edits, which the plan's "Required tests" section predicts and forbids "fixing"). Compared per RULE, never by total, as instructed.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `66vip-yit47`'s current `- Status:` and lifecycle directory, stating whether its region bound has landed. At REVIEW it was `to-review` in `pending/`, i.e. NOT landed, so the expected branch is the not-landed one; if it has advanced, say so and follow the other branch. State explicitly that `Item-Dependencies: none` is DELIBERATE (E-04 succeeds under both branches) rather than an omission. Also state that `66vip-yit47`'s scope does NOT include `status_set._ID_RE`, so one unbounded reader survives its fix (see V-07). Paste NEGATIVE proof that THIS plan introduced no identity-parser change: a diff or search over `_ID_LINE_RE` and any sibling reader showing this plan left the pattern and its region handling untouched. Paste proof that this plan's minting and collision paths read identity through ONE reader rather than a forked copy (show the call sites). THEN state the `59reh-rip26` verdict as OBSERVED, and say plainly whether it was resolved by `66vip-yit47` or is still outstanding; do NOT claim credit for a parser fix this plan did not make. Paste `git status --porcelain .aw/records/` proving NO records file was edited.
  - Observed evidence: `66vip-yit47` CURRENT STATE: `- Status: approved`, and its lifecycle directory is still `pending/` (`.aw/records/plans/pending/20260908-idcapture-01-66vip-yit47-bound-identity-extraction-to-the-metadata-region-so-a-quoted.ipd.md`; `ls -d .aw/records/plans/*/20260908-idcapture-01-66vip-yit47-*` matches only that pending path). IT HAS ADVANCED since review (`to-review` -> `approved`) but it has NOT LANDED: approved is not executed, so its region bound is not in the tree and the NOT-LANDED branch is the live one, exactly as the plan expected.
  `Item-Dependencies: none` IS DELIBERATE, not an omission. E-04 is written to succeed under both branches, so declaring a hard edge would block this plan behind an unexecuted sibling for no benefit. Stating it explicitly as V-04 requires.
  `66vip-yit47`'s SCOPE DOES NOT INCLUDE `status_set._ID_RE`. Its declared Scope-Paths are `agent_workflows/selectors.py, agent_workflows/check_engine.py, tests/test_selector_zero_open.py, tests/test_id_metadata_region.py`; `status_set.py` is in neither. So one unbounded identity reader survives its fix, and it is the one this plan's mint set is built on (see V-07 and backlog `16fep-ruq36`).
  NEGATIVE PROOF THAT THIS PLAN CHANGED NO IDENTITY PARSER:
    $ git diff agent_workflows/check_engine.py | grep -E "^[-+].*_ID_LINE_RE"
      (no output - NO diff line touches _ID_LINE_RE)
    $ git show HEAD:agent_workflows/check_engine.py | grep -n "_ID_LINE_RE = "
      895:_ID_LINE_RE = _re.compile(r"(?m)^- Id:\s*([0-9a-z]{6})\s*$")
    $ grep -n "_ID_LINE_RE = " agent_workflows/check_engine.py
      903:_ID_LINE_RE = _re.compile(r"(?m)^- Id:\s*([0-9a-z]{6})\s*$")
  The pattern is byte-identical; only its line number moved (docstring additions above it). `agent_workflows/status_set.py` and `agent_workflows/selectors.py` are NOT in `git diff --name-only` at all.
  ONE READER, NOT A FORK. The collision path reads identity through `check_engine._ID_LINE_RE` at its single site inside `check_collisions` (`m = _ID_LINE_RE.search(text)`), unchanged. The minting path reads identity through `artifact_adopt.repository_id6s` -> `scan_body_identities`, which is the EXISTING dialect-complete scanner already used by the adopt verb; this plan added no new identity regex anywhere (`git diff` introduces no `re.compile` for an id).
  `59reh-rip26` VERDICT, OBSERVED: STILL OUTSTANDING. After this plan's changes, `aw check all` reports 2 findings naming `59reh-rip26`, on `20260905-awmetastore-01-23far-dey58-...research-report.md` and `20260905-awmetastore-00-81guv-kiq29-...research-prompt.md`. It was resolved by NEITHER plan: `66vip-yit47` has not landed, and this plan deliberately made no parser change. This plan claims NO credit for a parser fix. Per OQ-03 the honest statement is that these two are the PROSE-MATCH artifact (both documents' real identities are `23far-dey58` and `81guv-kiq29`; each merely QUOTES a plan's metadata block), so they are not genuine collisions and will disappear when the reader is bounded, not because anything was edited.
    $ git status --porcelain .aw/records/
      (no modified records; the only entries anywhere under .aw/records/ are the four NEW backlog items this turn filed, which are additions, not edits)
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste all THREE commands' id6-collision output after the change (`aw check all`, `aw check all --all`, `aw doctor --agent`) and confirm in one sentence that the three sets are identical. Paste the wall-clock cost of `aw check all` before and after. Paste the per-rule finding counts before and after. THE LOAD-BEARING ASSERTION IS NOW NEGATIVE: show that `check.setid-collision` did NOT move toward its 86-with-retired figure and that `check.id6-identity-slot` did NOT gain the two walkthrough findings (`97gob-hif73`, `63tes-sec10`). If either moved, E-05 widened the shared enumeration instead of the id6 pass and this validation FAILS. Also state the id6-collision count as OBSERVED against the corrected baseline of ONE (not zero).
  - Observed evidence: ALL THREE SURFACES, id6-collision output AFTER the change:
    aw check all        : 10
    aw check all --all  : 10
    doctor-equivalent (include_retired=True): 10
    identical: True
  The three sets are IDENTICAL, so `aw check` and `aw doctor` no longer disagree about what a collision is. The ten, by location:
    20260824-skillpkgemit-01-25hin-sus95-wire-skill-package-emission-into-the-installer-run.backlog.md :: id6 25hin-sus95
    20260830-gatejrnl-01-68yig-zar56-executed-transition-pre-commit-gate-false-positive.backlog.md :: id6 68yig-zar56
    20260831-policygate-01-82nuy-jaw33-lifecycle-automation-policy.backlog.md :: id6 82nuy-jaw33
    20260901-findtwotier-01-58hev-def27-re-author-aw-find-as-two-tier-filesystem-first.backlog.md :: id6 58hev-def27
    20260901-hardreach-01-56did-soy12-hardened-profile-unreachable.backlog.md :: id6 56did-soy12
    20260905-awinbox-01-83hom-bof87-attention-inbox-waiting-count.backlog.md :: id6 83hom-bof87
    20260905-awmetastore-00-81guv-kiq29-where-aw-metadata-should-live.research-prompt.md :: id6 59reh-rip26
    20260905-awmetastore-01-23far-dey58-where-aw-metadata-should-live.gpt56solhigh.research-report.md :: id6 59reh-rip26
    20260908-corpuspin-01-44faq-hoj51-approval-gate-test-pinned-to-live-plan-corpus.backlog.md :: id6 44faq-hoj51
    20260908-grouporder-01-24jog-tup74-group-order-reset.backlog.md :: id6 24jog-tup74
  id6-COLLISION COUNT AS OBSERVED, against the corrected baseline of ONE (not zero): 1 -> 10, i.e. +9. EIGHT of the nine are ONE pre-existing defect this widening EXPOSED rather than caused: eight backlog items tracked in git HEAD under BOTH `graduated/` and `done/` with the same id6 (verified with `git ls-tree -r HEAD`, both paths present for all eight; `md5sum` shows the copies differ). Independently corroborated: `aw attention --format json` already reports `valid: false` with eight `attention.duplicate-id` violations naming exactly these pairs. Filed as backlog `71geh-zaf30`. The ninth is the `81guv-kiq29`/`23far-dey58` pair, which is the PROSE-MATCH artifact (V-04, OQ-03).
  THE LOAD-BEARING NEGATIVE ASSERTIONS, both HELD:
    check.setid-collision   before 0 after 0   (the widened-wholesale figure would have been 86)
    check.id6-identity-slot before 0 after 0   (the widened-wholesale figure would have been 3)
    97gob-hif73 present in identity-slot findings: False
    63tes-sec10 present in identity-slot findings: False
  Neither neighbour moved and neither walkthrough false positive was surfaced, so the widening hit the id6 pass ALONE rather than the shared enumeration. The separation WAS cleanly possible inside `check_collisions` (enumerate once with `include_retired=True`, tag each file `caller_visible`, and gate the setid and identity-slot passes on that tag), so no STOP-AND-REPORT condition arose. Guarded by `NeighbouringRulesMustNotWidenTests`, which asserts a retired setid conflict stays invisible by default yet IS reported when the caller asks, and that a retired walkthrough slot finding stays invisible.
  COST, measured in this worktree over three runs each (`check_collisions` on the real tree), BEFORE measured by stashing only the `check_engine.py` change:
    BEFORE run1 0.348s / run2 0.358s / run3 0.344s
    AFTER  run1 0.467s / run2 0.459s / run3 0.457s
  So about +0.11s (roughly 0.35s -> 0.46s) for the wider corpus, consistent with the plan's ~0.27 -> ~0.32s order of magnitude on a smaller tree. PER-RULE COUNTS BEFORE AND AFTER are pasted in full under V-03 and are not repeated here.
  - Result: pass

- [x] V-07 validates E-07
  - Required evidence: paste `status_set._ID_RE`'s pattern and its `re.MULTILINE` flag, plus a demonstration that it matches a `- Id:` line inside a fenced code block. Paste the comment added at the global-set helper, showing it states that the set is a conservative SUPERSET, that over-collection is safe for MINTING and wrong for CHECKING, and that `66vip-yit47` owns the bounding work. Paste a diff or search proving `status_set._ID_RE` itself was NOT changed by this plan. State where the finding was handed off (an existing plan, a new backlog item, or a note on `66vip-yit47`) and confirm this plan did not become the third editor of an identity reader.
  - Observed evidence: `status_set._ID_RE` PATTERN AND FLAGS, printed at execution time:
    pattern: ^-\s*Id:\s*([0-9a-z]{6})\s*$
    flags: 40 MULTILINE set: True
    match inside a fenced block: 59reh-rip26
  The demonstration fed it a document whose YAML front matter declares `id: 23far-dey58` while its body quotes a plan's metadata block inside a ```markdown fence; the reader returned `59reh-rip26`, i.e. the QUOTED id, confirming it is a third unbounded identity reader.
  THE COMMENT ADDED AT THE GLOBAL-SET HELPER (`artifact_core.global_id6s`), verbatim excerpt:
    THE RETURNED SET IS A CONSERVATIVE SUPERSET, NOT AN EXACT CENSUS, AND THAT ASYMMETRY IS THE
    POINT (IPD ``33tem-rom28`` E-07). It is built from readers that are UNBOUNDED, i.e. they match a
    ``- Id:``/``id:`` line ANYWHERE in a document including inside a fenced code block, so a research
    report QUOTING another artifact's metadata block contributes that quoted id6 here. Measured: the
    set holds ``59reh-rip26`` partly because two research documents quote it as an example.

    * For MINTING that over-collection is HARMLESS and even conservative: refusing to mint one
      already-quoted candidate costs one draw out of 36**6, and the result is still guaranteed not to
      collide with anything real.
    * For CHECKING it is WRONG, because treating a quotation as a declaration manufactures a
      collision finding for a document whose real identity is its own. That is a live defect and it
      is NOT fixed here; bounding the identity readers to the front-matter region is owned by IPD
      ``66vip-yit47`` (from backlog ``71hig-qib87``).

    THE SPECIFIC UNBOUNDED READER BEHIND THIS SET IS ``status_set._ID_RE``, and it is OUTSIDE
    ``66vip-yit47``'s declared scope (``selectors.py`` + ``check_engine.py``), so one unbounded reader
    survives even after that plan lands. Recorded as backlog ``16fep-ruq36`` rather than fixed here,
    because ``71hig-qib87`` warns that several plans editing these readers is what recreated parser drift
    before.
  It states all three required things: conservative SUPERSET, safe for MINTING and wrong for CHECKING, and `66vip-yit47` owns the bounding work.
  `status_set._ID_RE` WAS NOT CHANGED:
    $ git diff --name-only | grep -c status_set.py
      0
  The file does not appear in this plan's diff at all, so the pattern is untouched by construction.
  HANDOFF: filed as a NEW BACKLOG ITEM `16fep-ruq36` (`.aw/records/backlog/open/20260920-idreader3-01-16fep-ruq36-statusset-id-reader-unbounded.backlog.md`, `Work-Kind: bug`, `Blocks-Release: next`), which records the pattern, the fenced-block demonstration, the direction-of-error reasoning, and the recommendation to fold it into `66vip-yit47`'s region bound or widen that plan's Scope-Paths. THIS PLAN DID NOT BECOME THE THIRD EDITOR OF AN IDENTITY READER: it added no identity regex and modified none (`_ID_LINE_RE` byte-identical per V-04; `status_set.py` and `selectors.py` not in the diff).
  Additionally pinned by test, so the superset property cannot be silently assumed away: `tests/test_id6_global_mint.py::PurityAndSubsetContractTests::test_the_mint_set_over_collects_quoted_ids_and_that_is_deliberate` asserts a quoted `- Id:` inside a fenced block IS collected, with a message telling a future reader what to do if a bounding fix makes it fail.
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: paste `aw check research`'s output after the change and its unpiped exit code, showing that a clean per-type report no longer implies collision-clean. Quote the report line (or the scan result) that removes the false clean. State which of the three options E-06 implemented and why, and if a CLI edit turned out to be required, say so plainly as a scope-widening finding rather than committing it silently.
  - Observed evidence: `aw check research` AFTER THE CHANGE (run as `python3 -m agent_workflows check research`, which executes THIS worktree's code; note the installed `aw` shim resolves `agent_workflows` from the environment's site-packages, so it does not exercise these edits):
    AW check  research                                                         17 ms
    ✓ CONFORMS  81 research checked

    Findings:
      Issue: cross-tree collisions NOT checked by a per-type run
      - <collisions>
        1. <collisions>
        Fix: inspect <collisions> frontmatter and schema conformity.


    Evidence
      checked  81
      errors  1   warnings  0
  UNPIPED EXIT CODE (`python3 -m agent_workflows check research >/dev/null 2>&1; echo $?`): `0`. Agent mode agrees: `exit 0 outcome conforms findings 1`, with the single diagnostic `check.collisions-not-checked`.
  THE LINE THAT REMOVES THE FALSE CLEAN, quoted: `Issue: cross-tree collisions NOT checked by a per-type run`, carried in the Drift's `observed` field as "a per-type check does not run the cross-tree collision scan, so a clean result here does NOT mean collision-clean" with `recovery="aw check all"`. Before this change the same command printed `✓ CONFORMS 81 research checked` with `errors 0 warnings 0` and nothing else, over a tree that genuinely holds a collision.
  WHICH OF THE THREE OPTIONS, AND WHY: option THREE, have the report SAY that collisions are only checked in the full sweep, implemented as a new `info`-severity rule `check.collisions-not-checked`. Chosen because the plan explicitly authorizes it as "the cheapest honest answer" and OQ-02 is non-blocking precisely because every option removes the false clean; running the repo-wide scan on every per-type check would add a whole-repository inventory to the narrowest command (how a check gets dropped from a hook later), and a flag nobody passes removes no silence. `info` is load-bearing: `artifact_core.drift_exit_code` ignores it, so a conformant per-type run still exits 0 and no consumer's exit contract changes. OQ-02 REMAINS OPEN and the maintainer's; this implements the cheap option without foreclosing an upgrade. Full reasoning in DECISION 07-33tem-rom28-D4.
  NO CLI EDIT WAS REQUIRED. `agent_workflows/cli.py` is NOT in this plan's diff, so the Scope check's "cli.py is deliberately NOT in scope" held; the engine's own report sufficed.
  TWO SCOPE-WIDENING FINDINGS, reported rather than committed silently, per the instruction to say so plainly:
  (1) TWO TEST FILES NOT IN `- Scope-Paths:` were edited, because this change necessarily altered their expectations: `tests/test_check_recipe.py` (two assertions that asserted `findings == 0` on a clean per-type run, i.e. the very SILENCE E-06 removes) and `tests/test_check_engine.py` (one `EntryPointTests` row plus a new rule constant). Both were made STRICTER, not looser: each now pins the EXACT rule list `["check.collisions-not-checked"]` and still asserts `exit == 0` / `outcome == "conforms"`. `tests/test_check_engine.py`'s own row rationale already documented that the sweep's "one documented extra is the cross-tree collision pass", which is the distinction the notice makes explicit. Recorded as DECISION 07-33tem-rom28-D5.
  (2) `DECISIONS.md` was edited, adding ONE new `Applied (2026-09-20, IPD 33tem-rom28)` bullet to D140 as the plan's "Spec / documentation sync" section directs ("If an amendment is warranted, add to its Applied line"). D140's Context and Decision are UNTOUCHED, and the pre-existing "Enforcement gap identified" paragraph is left intact with the new bullet explaining which part of it is now historical and which part it did not anticipate. `DECISIONS.md` is not a `.spec.md`, so the spec-amendment declaration rule does not apply; no spec file was modified and no spec claims global-unique minting today.
  A THIRD, PRE-EXISTING defect surfaced by this work is reported and filed, not fixed: the human report above reads `errors 1` for what is an `info` finding, because `cli._run_check` tallies `err_cnt` by rule-name prefix (`not d.rule.startswith("warn")`) instead of by severity. It already mislabels the 76 pre-existing info-severity `check.ipd-uncarried-obligation` findings the same way (`aw check plans` renders `errors 428`). Exit codes are correct throughout. Filed as backlog `46cuh-fok63`; `cli.py` is out of scope.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This is Order 01 of a two-child Set. It owns PREVENTION and DETECTION; Order 02 (`87muw-vax54`) owns PRESENTATION on the lookup surfaces and depends on this one, because E-04 changes what counts as a collision and Order 02 must display the corrected answer rather than the current one.

EXECUTION CONTRACT. Commit only files this plan changed, path-scoped (`git commit -m msg -- <paths>`); never `git add -A` and never push. Re-locate every symbol by NAME, never by the line numbers cited here, because `check_engine.py` and the mint call sites are under concurrent edit. Do NOT edit or rename any file under `.aw/records/` as part of this work: if a genuine collision survives E-04, report it for a human. Paste ACTUAL command and test output; compare `aw check` findings per RULE and never by total. Verify the staged set with `git diff --cached --name-only` before every commit and re-verify after any failed hook.

POST-GATE LIFECYCLE MOVE. Do not claim done or move this plan to `.aw/records/plans/executed/` until `aw ipd lint --phase pre-transition` conforms and every `V-*` above carries concrete pasted evidence, including the three-command agreement check and the explicit `59reh-rip26` verdict.

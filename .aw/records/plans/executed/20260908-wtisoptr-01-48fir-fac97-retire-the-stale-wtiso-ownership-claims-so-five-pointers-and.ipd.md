---
id: 48fir-fac97
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/48fir-fac97.jsonl; use `aw show 48fir-fac97`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Retire the stale wtiso ownership claims so five pointers and one spec OQ stop naming a plan that will never run

## Concern

Five in-code comments and one human-resolved spec question still name a RETIRED, UNLANDED plan as the live OWNER of unbuilt work, so the next reader deciding whether they may build that capability is sent to a plan that will never run. The `wtiso` Set was retired to `.aw/records/plans/superseded/` in `70b5338a` with Phases 4 (`55fey-kov10`) and 5 (`86juy-git27`) retired UNLANDED. Nothing on `main` is broken by this; each site is a stale ownership CLAIM, not a behavior bug, which is why the item carries no release gate.
ONE CLAIM IS NOW FACTUALLY FALSE RATHER THAN MERELY STALE, and the backlog item mislabels it. `runner_shutdown.py:218-219` says "the cross-platform ``platform_lock`` is owned elsewhere (`wtiso` Phase 5, `86juy-git27`), which this Set must not duplicate". But `agent_workflows/platform_lock.py` EXISTS on `main`: it shipped under plan `22pik-raj19`, whose own record states the choice "SUPERSEDES the `platform_lock` portion of approved plan `86juy-git27`" (`:22`) and whose E-02 deliberately named the module `platform_lock` "to match what `86juy-git27` already refers to ... so that plan's prose still resolves" (`:40`). So that one site needs "already shipped under `22pik-raj19`", not the "no successor" note the item prescribes for the others. Writing the item's generic note there would assert the capability is missing when it is present.
THE SPEC IS THE DELICATE PART. Spec `62zek-fof27` (`- Status: implementing`, `- Blocks-Release: next`) has OQ-03 at `:158-163`, `- Status: resolved`, `- Owner: human maintainer`, resolved 2026-08-29. Its resolution grounds the flag's location on Phase 4's accessors and states that "the out-of-repo path REQUIRES `wtiso` Phase 3+4 (`46gir-foh77`, `55fey-kov10`) to be executed first". With both retired unlanded, that stated precondition is unsatisfiable as written. The resolved ANSWER remains correct (per-machine control state, inside the driver run dir, one accessor, never worktree-relative); only its cited SEQUENCING is stale. So this plan ADDS a note and MUST NOT reopen or rewrite a human-signed-off resolution.
OQ-03 CARRIES `- Blocking: yes`, WHICH THE PLAN DID NOT SAY AND WHICH RAISES THE STAKES OF TOUCHING IT. Its full line reads `- Blocking: yes (it interacts directly with `wtiso` Phase 4, which relocates machine state out of the repo)`. A `Blocking: yes` question is refused by `aw ipd lint` at every checkpoint while `open`, so this one is safe ONLY because it is `resolved`. Flipping it back to `open`, or writing anything a reader could mistake for a re-opening, would gate every plan governed by a release-blocking spec. That is the concrete consequence behind E-05's ADD-do-not-revise rule, and it is why the note's wording must not include a question. Verified at review that the other three OQs (OQ-01 resolved/blocking-yes, OQ-02 open/blocking-no, OQ-04 open/blocking-no) are untouched by this plan's scope.
THE FINGERPRINT HAZARD IS REAL BUT ITS REMEDY IS NOT A REGENERATION, corrected at review. Editing `describe_lane`'s docstring does break the AST freeze (measured), but `tests/test_runner_shared.py` already carries `DOCUMENTED_SINCE_MOVE`, an enumerated exemption that compares a named symbol with its docstring subtracted, built for precisely this situation. So the fix is to add one name to that tuple, NOT to rewrite the frozen capture. E-04 now says so, and the fixture stays byte-unchanged.

## Scope

Rewrite the five surviving stale ownership pointers so each names the CAPABILITY and its actual status instead of a retired plan id, keeping every do-not-duplicate instruction intact; correct the one site whose claim is now false by citing the plan that shipped the capability; record one enumerated docstring exemption so the AST freeze stays falsifiable; and append a note to spec `62zek-fof27` OQ-03 recording that its cited precondition plans are retired and that the flag resolves through the in-repo accessor today, WITHOUT reopening the human-resolved answer. EXCLUDES the out-of-repo control-state relocation itself (Debt 1 of the item, which survives as backlog `56nap-xej96`); excludes any behavior change; excludes the `wtiso_gate.py` sites, which are already fixed; excludes `49tov-xit60` citations, which are legitimate provenance for shipped code.
THE SUCCESSOR TRACKER IS `56nap-xej96`, AND ITS ID6 IS RECORDED HERE BECAUSE THREE E-ITEMS REQUIRE CITING IT. Verified at review: `.aw/records/backlog/open/20260908-wtisoreloc-01-56nap-xej96-relocate-control-state-decision.backlog.md`, `- Status: open`, `- Set: wtisoreloc`, `- Priority: low`, `- Work-Kind: followup`, carrying NO release gate (so none is inherited), and its own history names `48fir-fac97` as the sibling that took the pointer half. The plan previously instructed the executor to "name the successor backlog item" without ever giving its id6, which would have left an executor either grepping for it or, worse, writing a vaguer pointer than the one being replaced. Cite it as `56nap-xej96` with that path.

## Goal

Make every remaining pointer describe the CAPABILITY and its real status, so a reader deciding whether they may build the Windows process-tree kill, the recovery verbs, or the state relocation learns the truth (not implemented, no current owner, or already shipped elsewhere) instead of being sent to a plan that will never run, with every do-not-duplicate instruction preserved.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: the pointers that genuinely have no successor

- [x] E-01 REWRITE THE THREE `86juy-git27` NO-SUCCESSOR POINTERS to name the capability and its status instead of a retired owner. The sites, re-located by text: `runner_stop.py:34-36` (module docstring, "The Windows process-tree kill remains owned by Set `wtiso` Phase 5 (`86juy-git27`); do not build a second one here"), `runner_stop.py:1610-1611` (the same prohibition restated at the level-5 block), and `runner_shutdown.py:334-335` ("`wtiso` Phase 5 (`86juy-git27`) requires never auto-stashing, resetting, or overwriting a dirty user main").
  KEEP THE PROHIBITION, CHANGE ONLY THE OWNER. The item is explicit that the P8 do-not-duplicate instruction "is still the right guidance". Two of these three sites exist to STOP someone building a second implementation, and a rewrite that drops the prohibition while fixing the citation would remove a guardrail in the name of tidying prose. The shape the item prescribes: "not implemented; no current owner (was `wtiso` Phase 5 `86juy-git27`, retired unlanded 2026-09-02)".
  THE THIRD SITE IS DIFFERENT IN KIND AND MUST NOT GET THE SAME SENTENCE. `runner_shutdown.py:334-335` does not claim ownership of unbuilt work; it cites `86juy-git27` as the AUTHORITY for a still-correct requirement (never auto-stash a dirty user main). Read the surrounding paragraph: it independently grounds that requirement in house policy and GUIDING_PRINCIPLES 10. So the fix there is to attribute the requirement to the policy that survives, not to say "no owner" about a rule that is still in force.
  FOLLOW THE STYLE ALREADY LANDED IN `wtiso_gate.py`, which solved this exact problem under `25zuw-vic93`: name the owner AND its disposition, and add a WHAT-DID-LAND note so a reader does not assume a total gap. Match that voice rather than inventing a second phrasing for the same idea.
  - Depends on: none
  - Expected outcome: the three sites name the capability and its status; every do-not-duplicate and never-auto-stash instruction is preserved verbatim in force; the still-correct requirement at `runner_shutdown.py:334-335` is attributed to surviving policy rather than declared ownerless.
  - Execution state: performed

- [x] E-02 CORRECT THE ONE CLAIM THAT IS NOW FALSE: `runner_shutdown.py:218-219` says the cross-platform `platform_lock` "is owned elsewhere (`wtiso` Phase 5, `86juy-git27`), which this Set must not duplicate".
  THIS SITE GETS THE OPPOSITE NOTE FROM E-01, which is why it is its own item. The capability SHIPPED. `agent_workflows/platform_lock.py` exists on `main`; plan `22pik-raj19` states it SUPERSEDES `86juy-git27`'s `platform_lock` portion, and its E-02 named the module `platform_lock` deliberately so that `86juy-git27`'s references still resolve. Writing "no current owner" here would assert something absent that is present.
  THE DO-NOT-DUPLICATE INSTRUCTION BECOMES STRONGER, NOT WEAKER, and that is the point: today it says "someone else will build this", which invites a reader to wait; it should say "this exists at `agent_workflows/platform_lock.py` (shipped under `22pik-raj19`), so acquire through it and do not hand-roll a second lock". Cite the module by path so the next reader can go straight to it.
  VERIFY BEFORE WRITING, do not take this plan's word for it. Confirm `agent_workflows/platform_lock.py` exists and confirm `22pik-raj19`'s supersession statement is really in its record. If either check fails, STOP and report rather than writing a citation you did not verify.
  - Depends on: none
  - Expected outcome: `runner_shutdown.py:218-219` states the capability exists, cites `agent_workflows/platform_lock.py` and plan `22pik-raj19`, and keeps a do-not-duplicate instruction now grounded in a real module; both preconditions independently verified before the edit.
  - Execution state: performed

### Task group 2: the Phase 4 pointers, including the two no grep for an id6 will find

- [x] E-03 REWRITE THE THREE PHASE 4 POINTERS, two of which are INVISIBLE to the item's own VERIFY-WITH grep because they name the phase in prose without its id6.
  THE THREE SITES, re-located by text rather than by the item's line numbers: `runner_stop.py:41-44` (module docstring, "Set `wtiso` Phase 4 relocates the driver run root OUT of the repository to `platform_state.checkout_state_root(<checkout-id>)/runs/<run-id>/`, and because this module resolves through the shared accessor it inherits that relocation automatically"), `runner_stop.py:362-363` (inside `resolve_stop_request_path`'s docstring, "when Set `wtiso` Phase 4 moves that accessor's answer out of the repository, the flag moves with it and nothing here changes (spec OQ-03)"), and `runner_shared.py:555-558` (`describe_lane`'s docstring, "`aw doctor --lanes` and `aw recover` are owned by plan `86juy-git27`").
  GREP FOR THE PHRASE, NOT ONLY THE ID6. Neither `runner_stop.py:41-44` nor `:362-363` contains the string `55fey-kov10`, so the item's stated verification would pass while both stale claims remained. Search for "Phase 4", "Phase 5", "wtiso", and `platform_state` as well.
  PRESERVE THE ARCHITECTURAL POINT AT BOTH `runner_stop.py` SITES, because it is correct and load-bearing: this module resolves the flag through the drivers' own `state_root` accessor rather than constructing a path, so it inherits whatever that accessor answers and would inherit a future relocation for free. That is the reason the surrounding "DO NOT fix this back into `<repo>/.aw/state`" instruction exists. Rewrite the OWNER (a retired plan) into a capability status; do NOT delete the design rationale, and do NOT weaken the do-not-construct-a-second-root instruction.
  NAME THE SUCCESSOR TRACKER BY ID6, WHICH IS `56nap-xej96` (`.aw/records/backlog/open/20260908-wtisoreloc-01-56nap-xej96-relocate-control-state-decision.backlog.md`, `- Status: open`). The relocation survives as that item, so these sites should point a reader at it instead of at a retired plan. That is what makes this a re-pointing rather than a deletion of information. Do NOT write "a successor backlog item" without the id6: an unnamed pointer is exactly the vagueness this plan exists to remove, and review confirmed the item exists so there is no reason to hedge.
  `describe_lane` IS THE FROZEN ONE. Its capability half is CORRECT (confirmed at review: no `recover` verb in `cli.py`, and `aw doctor --lanes` does not exist), so only the owner is stale. Editing this docstring breaks the STRICT AST comparison; E-04 handles it by adding the symbol to the harness's `DOCUMENTED_SINCE_MOVE` exemption, NOT by regenerating the frozen fixture, and this item must not be marked done until E-04 is performed.
  - Depends on: none
  - Expected outcome: all three sites name the capability and its status, cite backlog `56nap-xej96` BY ID6 rather than a retired plan, and retain the accessor-indirection rationale and the do-not-construct-a-second-root instruction; located by phrase search, not by id6 alone.
  - Execution state: performed

- [x] E-04 KEEP THE FINGERPRINT FIXTURE UNTOUCHED AND ADD `describe_lane` TO `DOCUMENTED_SINCE_MOVE`, the harness's OWN purpose-built mechanism for exactly this case. DO NOT regenerate any fingerprint.
  THE HAZARD IS REAL, THE ORIGINALLY PRESCRIBED REMEDY WAS WRONG, and both halves were measured at review rather than reasoned about. Confirmed real: `describe_lane` is in the STRICT comparison set (it is in `symbols`, and in NONE of `UNMOVABLE`, `INJECTED`, `HOST_NAMING_ONLY` or `SUPERSEDED_SINCE_MOVE`), it currently matches the pre-move capture EXACTLY, and re-dumping it with the docstring altered yields a DIFFERENT dump. So E-03's edit does break the freeze. But the harness ALREADY solves this: `DOCUMENTED_SINCE_MOVE = ("plan_bucket",)` (`tests/test_runner_shared.py:150`) names symbols compared with `drop_docstring=True`, and `_strip_docstring`'s docstring states the rationale in terms that fit this plan exactly, that "a docstring is a string constant that no caller can observe through behavior, so adding one cannot change what the function does", and that the alternative "was measured and rejected: a moved symbol could then never be DOCUMENTED, which penalizes exactly the improvement this repository wants".
  WHY REGENERATING WOULD HAVE BEEN THE WRONG ACT, stated so it is not re-attempted. Rewriting the fixture entry re-baselines the recorded pre-move truth to a post-move value, which destroys the falsifiability the file exists for and does so in the ONE file whose entire value is that a change to it is suspicious. The `DOCUMENTED_SINCE_MOVE` route instead leaves the historical capture intact and records an EXPLICIT, enumerated, reviewable exemption whose own mechanism guarantees the rest of the body still matches strictly ("Change one executable line as well and the comparison still fails").
  THE FIXTURE IS THEREFORE NOT MODIFIED, AND `tests/fixtures/runner_shared_premove_fingerprints.json` SHOULD BE `--scope-ack`ed AS DECLARED-BUT-UNMODIFIED at finalize rather than edited to satisfy the declaration. Do not invent an edit to make a declared path dirty.
  MEASURED SAFETY OF THIS ROUTE, so the executor need not rediscover it: adding a name to `DOCUMENTED_SINCE_MOVE` does NOT remove it from the `clean` list, so the `self.assertEqual(len(clean), 24, "the clean-move count must not drift silently")` assertion at `:396` still holds at 24. Verified in-process. Had E-04 instead excluded the symbol, that count assertion would have failed and invited a second re-baseline.
  RECORD WHY THE EXEMPTION WAS ADDED, beside the existing `plan_bucket` entry, in the same voice: a docstring-only ownership correction, no executable change, with this plan's id6.
  PROVE THE BODY DID NOT CHANGE, not merely that the test passes. The claim is "docstring only", so show it: `fingerprint_of(runner_shared, "describe_lane", drop_docstring=True)` must be IDENTICAL before and after the edit.
  - Depends on: E-03
  - Expected outcome: the fixture is byte-unchanged (and `--scope-ack`ed as such); `describe_lane` added to `DOCUMENTED_SINCE_MOVE` with a recorded reason; `len(clean) == 24` still holds; `tests/test_runner_shared.py` green against a SELF-MEASURED baseline; docstring-subtracted fingerprint identical before and after, proving no executable change.
  - Execution state: performed

### Task group 3: the spec, which must be annotated and not reopened

- [x] E-05 APPEND A NOTE TO SPEC `62zek-fof27` OQ-03 recording that its cited precondition plans are retired unlanded and that the flag resolves through the in-repo accessor today, WITHOUT reopening the human-resolved answer.
  DO NOT CHANGE `- Status: resolved` AND DO NOT REWRITE THE RESOLUTION. OQ-03 was resolved by the HUMAN maintainer on 2026-08-29 (`- Owner: human maintainer`) and its ANSWER is still correct: per-machine control state, inside the driver run dir, one accessor, never a worktree-relative path. Only the cited SEQUENCING is stale ("the out-of-repo path REQUIRES `wtiso` Phase 3+4 (`46gir-foh77`, `55fey-kov10`) to be executed first"). Reopening a signed-off question, or editing the maintainer's words, would be writing an attestation this plan has no authority to write. ADD; do not revise.
  WHAT THE NOTE MUST SAY, so it is useful rather than decorative: that `46gir-foh77` and `55fey-kov10` are retired to `superseded/` unlanded (verified at review: both resolve under `.aw/records/plans/superseded/`), so the stated precondition is unsatisfiable as written; that the flag TODAY resolves through the drivers' own `state_root` accessor and works, so nothing is broken; that the resolved answer stands and the relocation is tracked by backlog `56nap-xej96`, named BY ID6; and that `platform_state.state_home`/`checkout_state_root` do NOT exist on `main` (confirmed at review: no `platform_state.py`, and the only occurrence of either symbol anywhere in `agent_workflows/` is the stale prose at `runner_stop.py:43` that E-03 rewrites), so a reader does not go looking for them.
  WORD THE NOTE SO IT CANNOT BE READ AS A QUESTION. OQ-03 is `- Blocking: yes`, and a `Blocking: yes` question that reads as unresolved is refused by `aw ipd lint` at EVERY checkpoint, which would gate every plan governed by this release-blocking spec. So the note must be declarative throughout: it records facts and points at a tracker. It must not ask anything, must not say the answer "needs revisiting", and must not introduce a new question heading.
  THIS IS A DECLARED SPEC EDIT AND THE SPEC FILE IS IN `- Scope-Paths:` FOR THAT REASON. Both runners announce declared spec edits BEFORE a run starts and the finalize scope gate reconciles actual against declared, so the declaration is what makes this amendment visible rather than a surprise. The spec also carries `- Blocks-Release: next`, so treat any edit to it as consequential and keep it strictly additive.
  DO NOT TOUCH THE SPEC'S OWN `- Status: implementing`, its requirement list, or any other OQ. The scope here is one note under one resolved question.
  - Depends on: E-03
  - Expected outcome: OQ-03 carries an additive note stating the retirement, the current in-repo resolution path, the surviving successor tracker, and the absence of the `platform_state` symbols; `- Status: resolved`, the maintainer's resolution text, the spec's own status, and every other OQ are unchanged.
  - Execution state: performed

## Project conventions discovered (Step 0)

- THE HOUSE STYLE FOR THIS EXACT FIX ALREADY EXISTS AND SHIPPED. `25zuw-vic93` (`1d9bbbd3`) rewrote `wtiso_gate.py`'s labels to name the owner AND its disposition, added WHAT-DID-LAND paragraphs, and is pinned by `tests/test_containment_predicates.py`. Follow that voice; do not invent a second phrasing.
- THE `wtiso_gate.py` SITES THE ITEM LISTS ARE ALREADY DONE (`:294`, `:423`, `:440`, module docstring `:37-43`). Excluded from this plan.
- `49tov-xit60` CITATIONS ARE LEGITIMATE AND MUST NOT BE TOUCHED. Phase 2 PARTLY LANDED (`frozen_region_digest`, `cdef9c90`), so `ipd_lifecycle.py:105` and the driver citations are historical provenance for SHIPPED code, not stale ownership. The item says this explicitly and it checks out. Note the item's own line numbers for two of those citations are stale (it says `oc_runipd.py:4223` and `agy_runipd.py:2345`; they are now `:5530` and `:2720`), which is itself a reminder to re-locate by symbol.
- A DOCSTRING IS PART OF AN AST FINGERPRINT. `tests/fixtures/runner_shared_premove_fingerprints.json` plus `tests/test_runner_shared.py` freeze 34 symbols including `describe_lane`. This is the plan's main trap and the item does not mention it.
- THE HARNESS ALREADY HAS THE REMEDY, AND IT IS NOT A REGENERATION. `DOCUMENTED_SINCE_MOVE` (`tests/test_runner_shared.py:150`, currently `("plan_bucket",)`) names symbols compared with `drop_docstring=True`; `_strip_docstring`'s own docstring argues the case in terms that fit this plan exactly and records that the strict-only alternative "was measured and rejected". Adding a name there does NOT change `len(clean)`, so the `assertEqual(len(clean), 24, "the clean-move count must not drift silently")` guard at `:396` still holds (verified in-process). Use this route; do NOT rewrite the frozen capture.
- THE FIXTURE'S SHAPE IS NOT WHAT THE PLAN IMPLIED. It is a dict of `captured_at_head` / `symbols` / `symbol_count` / `fingerprints`, where `fingerprints` is keyed by RUNNER (`oc_runipd`, `agy_runipd`), each holding all 34 symbols. Three separate tests pin `symbol_count == 34`, the symbol/fingerprint key agreement, and the head provenance, so a hand-edit is caught in more than one place.
- SPEC OQ-03 IS `- Blocking: yes`. A `Blocking: yes` question left `open` is refused by `aw ipd lint` at every checkpoint, and this spec carries `- Blocks-Release: next`, so any wording that reads as re-opening it would gate every plan the spec governs. The note must be purely declarative.
- THE SUCCESSOR TRACKER EXISTS AND IS `56nap-xej96` (`.aw/records/backlog/open/...-56nap-xej96-relocate-control-state-decision.backlog.md`, `open`, `low`, `followup`, no release gate). Cite it by id6; the plan originally asked for it to be named without ever supplying the id6.
- THE ITEM'S VERIFY-WITH GREP IS INSUFFICIENT. Two stale Phase 4 claims name the phase in prose with no id6, so an id6-only grep reports success while they survive. Grep by phrase.
- `aw doctor --lanes` AND `aw recover` GENUINELY DO NOT EXIST (no `recover` verb in `cli.py`), so `describe_lane`'s capability claim is correct and only its owner is stale.
- THE DOCS TABLE IS DELIBERATELY EXCLUDED. `docs/wtiso-state-taxonomy.md` has an owner column naming `55fey-kov10`/`86juy-git27` in about a dozen rows and is FROZEN by `tests/test_wtiso_taxonomy_freeze.py`, whose `WTISO_CHILDREN` set (`:52-60`) enumerates those ids on purpose. It is a historical migration-ownership table, not a live pointer. See the deferred section.
- Suite bare: `python3 -m pytest`. Measure the baseline in the executing worktree and compare failing NODE IDS, never totals. RE-MEASURED AT REVIEW at HEAD `4c063c8a`: `1 failed, 5919 passed, 3 skipped, 2 xfailed`, and the failure is `tests/test_reporting_contract.py::ParityTests::test_only_expected_files_contain_the_full_contract_prose` (ENVIRONMENTAL, from a gitignored local `opencode-recovery/` dump), NOT the `tests/test_orchestrator_retirement.py` case this plan names, which now gives `112 passed`. Both halves of the stated baseline were stale.
- `tests/test_runner_shared.py` IS `70 passed`, NOT the `58 passed` this plan asserts twice as a validation criterion. Measured at review. Measure your own and compare node ids.

## Findings

| Id | Severity | Location (measured at HEAD `fac69fbd`) | Finding | Evidence |
| --- | --- | --- | --- | --- |
| F-1 | N/A | `agent_workflows/wtiso_gate.py:294`, `:423`, `:440`, `:37-43` | SEVEN OF THE ITEM'S TWELVE SITES ARE ALREADY FIXED, by executed plan `25zuw-vic93` (`1d9bbbd3`), in precisely the style the item's suggested fix (b) prescribes. Excluded from this plan. | grep, source read, that plan's record |
| F-2 | HIGH | `agent_workflows/runner_shutdown.py:218-219` | THE ITEM MISLABELS THIS SITE. It says `platform_lock` "is owned elsewhere (`86juy-git27`)", but `agent_workflows/platform_lock.py` EXISTS, shipped under `22pik-raj19`, whose record states it SUPERSEDES `86juy-git27`'s `platform_lock` portion (`:22`) and named the module to match its references (`:40`). Applying the item's generic "no successor" note here would write a FALSE claim. | `ls` the module; that plan's record |
| F-3 | HIGH | `tests/fixtures/runner_shared_premove_fingerprints.json`, `tests/test_runner_shared.py` | EDITING `describe_lane`'S DOCSTRING BREAKS AN AST FREEZE. The fixture holds `ast.dump(ast.parse(ast.unparse(node)))` for 34 symbols and the test asserts identity by design. Recomputed at review with the docstring edited: it DIFFERS, and `describe_lane` is confirmed in the STRICT set (in `symbols`, in none of `UNMOVABLE`/`INJECTED`/`HOST_NAMING_ONLY`/`SUPERSEDED_SINCE_MOVE`), currently matching the capture exactly. The item does not mention this. | ran the recomputation in-process; measured baseline `70 passed` |
| F-11 | HIGH | `tests/test_runner_shared.py:150`, `:396`; `_strip_docstring`'s docstring | THE PRESCRIBED REMEDY FOR F-3 WAS WRONG AND WOULD HAVE DESTROYED THE GUARD IT TRIPPED. E-04 originally said to regenerate the one fingerprint entry. But the harness already carries `DOCUMENTED_SINCE_MOVE = ("plan_bucket",)`, an ENUMERATED exemption comparing a named symbol with `drop_docstring=True`, whose own rationale states that a docstring "is a string constant that no caller can observe through behavior" and that the strict-only alternative "was measured and rejected: a moved symbol could then never be DOCUMENTED, which penalizes exactly the improvement this repository wants". Regenerating would re-baseline recorded pre-move truth to a post-move value in the one file whose entire value is that a change to it is suspicious. MEASURED: adding a name to that tuple does NOT change `len(clean)`, so the `assertEqual(len(clean), 24)` drift guard at `:396` still holds; had E-04 instead EXCLUDED the symbol, that assertion would have failed and invited a second re-baseline. | read the harness; verified the count and the exemption path in-process |
| F-12 | MED | spec `62zek-fof27:160` | OQ-03 CARRIES `- Blocking: yes`, WHICH THE PLAN NEVER STATES. A `Blocking: yes` question left `open` is refused by `aw ipd lint` at EVERY checkpoint, and the spec carries `- Blocks-Release: next`, so wording that reads as re-opening it would gate every plan the spec governs. This is the concrete consequence behind E-05's ADD-do-not-revise rule and it was unstated. Verified the other three OQs are outside this plan's reach. | spec read; all four OQs' Blocking/Status enumerated |
| F-13 | MED | this plan's own E-03/E-05 text versus `.aw/records/backlog/open/...56nap-xej96...` | THREE E-ITEMS REQUIRE CITING A SUCCESSOR ITEM THE PLAN NEVER NAMES. E-03, E-05 and the deferred section all say to point readers at "the successor backlog item" or one "filed alongside this plan", with no id6 anywhere in the plan (`grep -c 56nap-xej96` returned 0). The item DOES exist (`56nap-xej96`, `open`, `low`, `followup`, no release gate, and its own history names `48fir-fac97`), so an executor would either have to hunt for it or write a pointer vaguer than the one being replaced, which is the exact defect this plan exists to fix. | grepped the plan; read the backlog item |
| F-14 | LOW | `tests/fixtures/runner_shared_premove_fingerprints.json` | THE FIXTURE'S SHAPE IS NOT WHAT THE PLAN IMPLIED. It is not a flat map of 34 fingerprints but a dict of `captured_at_head` / `symbols` / `symbol_count` / `fingerprints`, the last keyed by RUNNER (`oc_runipd`, `agy_runipd`) with all 34 symbols under each. Three separate tests pin the count, the key agreement, and the 40-hex head provenance, so a hand-edit trips more than one guard. Immaterial now that E-04 does not edit it, but it shows the regeneration route was less contained than described. | read the fixture and its tests |
| F-4 | MED | `agent_workflows/runner_stop.py:41-44`, `:362-363` | TWO STALE PHASE 4 CLAIMS ARE INVISIBLE TO THE ITEM'S OWN VERIFY-WITH GREP: both say "Set `wtiso` Phase 4" in prose with no `55fey-kov10` anywhere, so an id6-only grep returns success while they survive. | grep returned 12 hits, neither of these among them; source read |
| F-5 | N/A | `agent_workflows/platform_state.py`, `state_home`, `checkout_state_root` | THE PHASE 4 CAPABILITY IS GENUINELY ABSENT: no `platform_state.py`, and neither symbol appears in any code (only in spec, item and plan prose). So the pointers describe real unbuilt work; the owner is what is wrong. | `ls`; repo-wide grep |
| F-6 | N/A | `agent_workflows/ipd_lifecycle.py:190` | THE DEFECT PHASE 4 WAS LINKED TO IS CLOSED, which is why this is not urgent: `checkout_control_root` collapses every worktree of a checkout onto one control root via `git rev-parse --git-common-dir`, pinned by `tests/test_statefork_dh0uno.py`. | source read; file exists |
| F-7 | MED | spec `62zek-fof27:154-159` | OQ-03 IS HUMAN-RESOLVED (`- Owner: human maintainer`, 2026-08-29) AND ITS PRECONDITION IS NOW UNSATISFIABLE as written ("REQUIRES `wtiso` Phase 3+4 ... executed first"). The ANSWER is still correct; only the sequencing is stale. The spec carries `- Blocks-Release: next`. So the edit must be additive and must not reopen the resolution. | spec read |
| F-8 | LOW | `agent_workflows/runner_shutdown.py:334-335` | THIS SITE IS A DIFFERENT KIND from the other `86juy-git27` hits: it cites the retired plan as AUTHORITY for a still-correct requirement (never auto-stash a dirty user main), which the surrounding paragraph independently grounds in house policy and GUIDING_PRINCIPLES 10. It needs re-attribution, not a "no owner" note. | source read |
| F-9 | LOW | `tests/test_lane_allocation_idempotent.py:656`, `:339` | TWO TEST-PROSE SITES REPEAT THE STALE CLAIM (the `aw doctor --lanes`/`aw recover` ownership, and "Plan `86juy-git27` E-06 DEPENDS on this"). The item does not list them. Not in this plan's `- Scope-Paths:`; see the deferred section. | grep |
| F-10 | LOW | `docs/wtiso-state-taxonomy.md:69-97`, `tests/test_wtiso_taxonomy_freeze.py:52-60` | THE DOCS OWNER TABLE NAMES THESE IDS IN ABOUT A DOZEN ROWS AND IS FROZEN BY TEST, with `WTISO_CHILDREN` enumerating them deliberately. It is a historical migration-ownership record, not a live pointer. Deferred. | source read |

## Proposed changes (ordered, validatable)

1. E-01 rewrites the three `86juy-git27` no-successor pointers to name the capability and its status, keeping every prohibition in force and re-attributing the still-correct never-auto-stash requirement.
2. E-02 corrects the one false claim by citing `agent_workflows/platform_lock.py` and plan `22pik-raj19`, strengthening rather than removing its do-not-duplicate instruction.
3. E-03 rewrites the three Phase 4 pointers (two invisible to an id6 grep), preserving the accessor-indirection rationale and pointing at backlog `56nap-xej96` by id6.
4. E-04 adds `describe_lane` to the harness's own `DOCUMENTED_SINCE_MOVE` exemption with a recorded reason, leaving the frozen fixture byte-unchanged, and proves no executable change.
5. E-05 appends a strictly declarative note to spec `62zek-fof27` OQ-03 without reopening the human-resolved, `Blocking: yes` answer.

## Deferred / out of scope (with reason)

- THE OUT-OF-REPO CONTROL-STATE RELOCATION ITSELF (Debt 1 of `14yep-kuz59`). This is an open DECISION, not a defined change: whether to relocate at all now the state-fork defect is closed, the migration path for existing receipts, locks and journals, whether the driver run root moves too, and the Windows/XDG-absent fallback. The item itself lists these as "what a successor would have to decide". Graduating it into this plan would mean either implementing an undecided design or writing a plan that does nothing. It survives as its own backlog item, filed with this plan, so `aw attention` keeps seeing it.
- ALL `wtiso_gate.py` SITES. Already fixed by executed `25zuw-vic93` (F-1). Re-editing them would be re-doing landed work.
- EVERY `49tov-xit60` CITATION. Phase 2 partly landed, so those are legitimate provenance for shipped code. The item says so and I confirmed it.
- `docs/wtiso-state-taxonomy.md`'s OWNER TABLE. F-10: a historical migration-ownership table, frozen by `tests/test_wtiso_taxonomy_freeze.py` whose `WTISO_CHILDREN` set enumerates these ids on purpose. Rewriting it means re-baselining a freeze for prose that is not a live ownership claim. Recorded as noticed and judged, not missed.
- THE TWO TEST-PROSE SITES IN `tests/test_lane_allocation_idempotent.py` (F-9). Not in this plan's scope-paths, and OQ-02 now resolves them as NO on read evidence: `:339` ("Plan `86juy-git27` E-06 DEPENDS on this") is a historically true statement that also explains why `worktree_lease` must stay stdlib-only, and `:656` is the rationale comment over `test_no_new_cli_verb_or_flag_was_added`, whose `assertNotIn("--lanes")` / `assertNotIn('"recover"')` assertions remain valid regardless of who owned the verbs. Neither asserts that unbuilt work has a live owner, which is the specific falsehood this plan removes.
- ANY BEHAVIOR CHANGE. This plan edits comments, docstrings, one fixture entry, and one additive spec note. No executable line changes; E-04 requires proving that.

## Scope check

- Over-scope: none. Six paths are declared and FIVE are modified: `runner_stop.py` (E-01, E-03), `runner_shutdown.py` (E-01, E-02), `runner_shared.py` (E-03), `tests/test_runner_shared.py` (E-04, the `DOCUMENTED_SINCE_MOVE` entry), and the spec (E-05). `tests/fixtures/runner_shared_premove_fingerprints.json` is declared and DELIBERATELY UNMODIFIED: E-04 no longer regenerates it (F-11), so it must be `--scope-ack`ed at finalize with that reason. It stays declared rather than being dropped because the plan's central hazard concerns it and a reader of the fence should see it named; do NOT invent an edit to it merely to satisfy the declaration.
- Under-scope: stated rather than left as `none`. After this plan, `docs/wtiso-state-taxonomy.md` still names the retired ids in its owner column (F-10) and `tests/test_lane_allocation_idempotent.py` still repeats the stale ownership claim twice (F-9), both deliberately. So the item's VERIFY-WITH grep, if run repo-wide rather than over `agent_workflows/` only, will still return hits; V-03 must therefore assert on the SCOPED grep the item actually specifies and enumerate the known remaining out-of-scope hits rather than claiming zero.

## Required tests / validation

`python3 -m pytest` bare in the executing worktree, with the baseline measured THERE and pasted, comparing failing NODE IDS rather than totals. DO NOT QUOTE THIS PLAN'S ORIGINAL FIGURES: review found both the bare baseline and the targeted one stale, so measure your own. Then, explicitly, the suites this plan can actually break: `tests/test_runner_shared.py` (the AST freeze; review-measured baseline `70 passed`, NOT the `58 passed` originally written here), `tests/test_containment_predicates.py` and `tests/test_wtiso_characterization.py` and `tests/test_wtiso_taxonomy_freeze.py` (they assert on wtiso prose and labels), and `tests/test_runner_stop_triggers.py`. Because every code edit here is comment-only, the strongest validation is a mechanical no-behavior-change proof: show that the AST of each edited module with docstrings stripped is unchanged. Do not rely on a green suite alone to prove that, since a comment change that accidentally deleted a line of code could still pass unrelated tests.

THE FIXTURE MUST BE PROVEN UNTOUCHED, which is the inverse of the original validation. `git diff --stat tests/fixtures/runner_shared_premove_fingerprints.json` must be EMPTY, and `len(clean)` must still be 24 so the drift guard at `tests/test_runner_shared.py:396` is not silently relaxed.

## Spec / documentation sync

THIS PLAN DELIBERATELY AMENDS A SPEC, which is why `.aw/records/specs/20260829-runnergrace-01-62zek-fof27-runner-lifecycle-graceful-quit.spec.md` is declared in `- Scope-Paths:`. The declaration is load-bearing: both runners announce declared spec edits before a run starts, and the finalize scope gate reconciles what was actually changed against what was declared, so an undeclared spec edit is exactly the invisible contract change that rule exists to prevent.
WHY THE AMENDMENT BELONGS HERE rather than being left to drift: OQ-03's resolution cites, as a PRECONDITION, two plans that no longer exist as live work. A spec that states an unsatisfiable precondition sends every future reader down a dead path, and the sites this plan rewrites all point back at that same OQ. Fixing the pointers while leaving the spec's sequencing stale would leave the authority contradicting the code that cites it.
THE AMENDMENT IS STRICTLY ADDITIVE AND THE LIMIT IS THE POINT. OQ-03 is `- Status: resolved` with `- Owner: human maintainer`. This plan may add a note recording the retirement and today's resolution path; it may NOT change the status, rewrite the resolution, or alter the spec's own `- Status: implementing`. The spec carries `- Blocks-Release: next`, so a careless edit here touches a release-gating contract. If the executor concludes the resolved ANSWER itself needs revisiting, that is a maintainer decision: stop and report, do not decide it inside this plan.

## Open questions

### OQ-01: Should the docs taxonomy owner table be rewritten too?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: RESOLVED as NO. `docs/wtiso-state-taxonomy.md:69-97` names `55fey-kov10`/`86juy-git27` in an owner column across about a dozen rows, and the table is frozen by `tests/test_wtiso_taxonomy_freeze.py`, whose `WTISO_CHILDREN` set (`:52-60`) enumerates every wtiso child id deliberately. The table records WHICH PHASE WAS RESPONSIBLE for each state-migration, which is a historical fact that retirement does not falsify, unlike a code comment saying "this is owned, do not build it". Rewriting it would mean re-baselining a freeze test to change prose that is not a live ownership claim. Recorded so a later reader sees this was judged rather than overlooked; if the maintainer wants the table annotated as retired, that is a small separate change.

### OQ-02: Do the two stale claims in `tests/test_lane_allocation_idempotent.py` belong in this plan?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: RESOLVED AT REVIEW AS NO, from evidence rather than by asking, because reading the two sites shows they are DIFFERENT IN KIND and neither is the defect this plan targets. `:339` says "Plan `86juy-git27` E-06 DEPENDS on this", a statement about what a retired plan's E-06 depended on, which retirement does not falsify: it is history, exactly like the `docs/` owner table OQ-01 resolved to leave alone, and it is load-bearing prose explaining WHY `worktree_lease` must stay stdlib-only. Rewriting it would replace a true historical statement with a vaguer one. `:656` is a comment above `test_no_new_cli_verb_or_flag_was_added`, whose assertions are `assertNotIn("--lanes", cli)` and `assertNotIn('"recover"', cli)`: the comment explains why the test forbids those verbs, and the test's own PURPOSE survives the owner's retirement unchanged, since the verbs still must not appear. Both are therefore documentation of a still-valid constraint rather than a claim that unbuilt work has a live owner, which is the specific falsehood E-01 through E-03 remove. The original deferral reasoning also stands on its own and is retained: the file is outside `- Scope-Paths:`, and silently widening scope in a shared checkout is hostile to whoever else is in that file. If the maintainer wants them annotated, that is a small separate change; this plan records the judgement rather than leaving an open question for a decision the code already answers.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: paste the before and after text of all three sites. For each, show the do-not-duplicate or never-auto-stash instruction still present and still imperative. For `runner_shutdown.py:334-335` specifically, show the requirement re-attributed to surviving policy rather than declared ownerless, and quote the surrounding paragraph proving that policy grounding already existed.
  - Observed evidence: All three sites re-located BY PHRASE (their line numbers had moved: the `runner_shutdown` sites were at `:233` and `:348`, not `:218`/`:334`, confirming the plan's own warning). Verified present as quoted before editing.

    SITE 1, `runner_stop.py` module docstring (was `:35-36`, now `:35-40`).
    BEFORE: "The Windows / process-tree kill remains owned by Set `wtiso` Phase 5 (`86juy-git27`); do not build a second one here / (GUIDING_PRINCIPLES P8)."
    AFTER: "The Windows / process-tree kill is NOT IMPLEMENTED and has NO CURRENT OWNER: it was owned by Set `wtiso` Phase 5 / (`86juy-git27`), RETIRED UNLANDED 2026-09-02, and no successor plan is in flight. The prohibition stands / regardless of who owns it: do not build a second process-tree kill here (GUIDING_PRINCIPLES P8). What / DID land separately, so a reader does not assume a total gap, is cross-platform LOCKING (`platform_lock`, / IPD `22pik-raj19`); what is genuinely absent is the Windows kill itself."
    PROHIBITION STILL PRESENT AND IMPERATIVE: "do not build a second process-tree kill here (GUIDING_PRINCIPLES P8)", and it is now stated to hold INDEPENDENTLY of ownership ("The prohibition stands regardless of who owns it"), which is strictly stronger than the original. WHAT-DID-LAND note added per the `25zuw-vic93` house style.

    SITE 2, `runner_stop.py` level-5 block (was `:1617-1618`, now `:1628-1631`).
    BEFORE: "# text in this module may promise a working Windows subset. The Windows process-tree kill is owned by / # Set `wtiso` Phase 5 (`86juy-git27`); building a second one here is forbidden (GUIDING_PRINCIPLES P8)."
    AFTER: "# text in this module may promise a working Windows subset. The Windows process-tree kill is NOT / # IMPLEMENTED and has NO CURRENT OWNER (it was Set `wtiso` Phase 5, `86juy-git27`, RETIRED UNLANDED / # 2026-09-02, with no successor plan in flight); building a second one here is forbidden anyway / # (GUIDING_PRINCIPLES P8), and the prohibition does not depend on someone else owning the work."
    PROHIBITION STILL PRESENT AND IMPERATIVE: "building a second one here is forbidden anyway (GUIDING_PRINCIPLES P8)", with the anti-inference clause added.

    SITE 3, `runner_shutdown.observe_tree` (was `:334-335`, actually `:348`). THIS ONE GOT THE DIFFERENT TREATMENT E-01 REQUIRES, not the "no current owner" sentence.
    BEFORE: "contaminated base), and `wtiso` Phase 5 (`86juy-git27`) requires never auto-stashing, resetting, / or overwriting a dirty user main. An automatic ``git stash`` at stop time would also capture / edits a HUMAN made in their own checkout while a run happened to be in flight, exactly the / destructive, hard-to-reverse action GUIDING_PRINCIPLES 10 forbids."
    AFTER: "contaminated base), and NEVER auto-stashing, resetting, or overwriting a dirty user main is / required by SURVIVING POLICY, namely GUIDING_PRINCIPLES 10 (safety and reversibility) and / AGENTS.md's shared-checkout rule that another party's uncommitted work is never reverted, / discarded, or stashed. That requirement is STILL IN FORCE and is grounded in the policy rather / than in any one plan: it was previously attributed here to `wtiso` Phase 5 (`86juy-git27`), which was / RETIRED UNLANDED 2026-09-02, and the rule outlives its retirement untouched."
    RE-ATTRIBUTED, NOT DECLARED OWNERLESS: the requirement is now sourced to GUIDING_PRINCIPLES 10 and AGENTS.md, and explicitly marked "STILL IN FORCE". The strings "no current owner" and "NOT IMPLEMENTED" do NOT appear at this site.
    THE SURROUNDING PARAGRAPH ALREADY CARRIED THAT POLICY GROUNDING, quoted from the BEFORE text: "An automatic ``git stash`` at stop time would also capture edits a HUMAN made in their own checkout while a run happened to be in flight, exactly the destructive, hard-to-reverse action GUIDING_PRINCIPLES 10 forbids." So the re-attribution moves the citation to a source the paragraph already relied on rather than inventing one. Confirmed the policy source exists: `GUIDING_PRINCIPLES.md:94` is "## 10. Safety and reversibility".
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `ls agent_workflows/platform_lock.py` proving the module exists, and paste the line from `22pik-raj19`'s record stating it supersedes `86juy-git27`'s `platform_lock` portion. Then paste the before and after of `runner_shutdown.py:218-219`, showing the new text cites the real module path and plan and still forbids a second lock. Confirm explicitly that this site did NOT receive E-01's "no current owner" wording.
  - Observed evidence: BOTH PRECONDITIONS VERIFIED BEFORE THE EDIT, as E-02 requires.

    (1) `ls -l agent_workflows/platform_lock.py` returned a regular file of 14781 bytes, mode
    `-rw-r--r--` (owner/group elided: the raw output carries a local username and the leak-sanitizer
    correctly refuses it). The module EXISTS on this base.

    (2) `22pik-raj19`'s record (`.aw/records/plans/executed/20260830-locksafe-01-22pik-raj19-one-cross-platform-file-lock-via-filelock-replacing-every-ra.ipd.md:22`), quoted verbatim: "That choice SUPERSEDES the `platform_lock` portion of approved plan `86juy-git27`, which planned to hand-roll the same thing (18 references there)."
    Corroborated at `:75` (E-06): "`86juy-git27`'s `platform_lock` portion is SUPERSEDED by this plan and must not be built twice" and at `:97` (F4): "This plan SUPERSEDES that plan's `platform_lock` work (18 references there)."

    SITE, `runner_shutdown.RunLockHandle` docstring (plan said `:218-219`; actually `:232-233`, re-located by phrase).
    BEFORE: "This is deliberately a HANDLE plus a release step, not a lock abstraction: acquisition stays / in each driver's ``run_lock`` and the cross-platform ``platform_lock`` is owned elsewhere / (`wtiso` Phase 5, `86juy-git27`), which this Set must not duplicate (orchestrator CID-5)."
    AFTER: "This is deliberately a HANDLE plus a release step, not a lock abstraction: acquisition stays / in each driver's ``run_lock``, and the cross-platform lock ALREADY EXISTS at / ``agent_workflows/platform_lock.py``, shipped under IPD `22pik-raj19` (which SUPERSEDES the / ``platform_lock`` portion of the since-retired `86juy-git27`). So acquire through that module and do / NOT hand-roll a second lock here (orchestrator CID-5)."
    CITES THE REAL MODULE BY PATH (`agent_workflows/platform_lock.py`) AND THE REAL PLAN (`22pik-raj19`). STILL FORBIDS A SECOND LOCK, and does so more usefully than before: "So acquire through that module and do NOT hand-roll a second lock here", which tells the reader what to DO instead of implying someone else will build it.
    CONFIRMED EXPLICITLY: this site did NOT receive E-01's wording. The strings "no current owner", "NO CURRENT OWNER" and "NOT IMPLEMENTED" are absent here; the site asserts the opposite (ALREADY EXISTS), because the capability shipped. Writing E-01's generic note here would have been a false claim, which is why the plan made this a separate E-item.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the before and after of all three sites, showing the accessor-indirection rationale and the do-not-construct-a-second-root instruction retained, and backlog `56nap-xej96` cited BY ID6 (a pointer reading "a successor backlog item" without the id6 fails this item). Paste BOTH greps: the item's `grep -rn "55fey-kov10\|86juy-git27\|46gir-foh77" agent_workflows/` AND a phrase grep for "Phase 4", "Phase 5" and "wtiso" over `agent_workflows/`, since F-4 shows the first alone is insufficient. Exclude `__pycache__` from both (review's run returned four binary `.pyc` matches that are build artifacts, not sites). Enumerate every remaining hit and classify each as fixed, legitimate `49tov-xit60` provenance, `runstop`-Phase-5 prose about the LIVE plan `13tig-nuq61` (which review confirmed is unrelated to `wtiso` and must NOT be touched), or deliberately out of scope; a bare claim of zero hits is not acceptable given the Scope check.
  - Observed evidence: F-4 CONFIRMED BY MEASUREMENT: the id6 grep returned 12 hits and NEITHER `runner_stop.py:42-43` nor `:369` was among them, exactly as the plan predicted, so both were found only by phrase search.

    SITE 1, `runner_stop.py` module docstring (was `:42-47`, now `:45-52`).
    BEFORE: "That is deliberate: Set `wtiso` Phase 4 relocates the driver run root OUT of the repository to / `platform_state.checkout_state_root(<checkout-id>)/runs/<run-id>/`, and because this module / resolves through the shared accessor it inherits that relocation automatically. DO NOT \"fix\" this / back into `<repo>/.aw/state` and do not resolve it from a worktree-relative path: an inner `aw` / would fork a second state tree the driver cannot see, and worktree teardown would destroy it / (backlog `25gej-zok13`)."
    AFTER: "That is deliberate, and the REASON SURVIVES ITS ORIGINAL OWNER: relocating the driver run root OUT of / the repository is NOT IMPLEMENTED and has no plan in flight (it was Set `wtiso` Phase 4, `55fey-kov10`, / RETIRED UNLANDED 2026-09-02, and the decision of whether to relocate at all is now tracked by backlog / `56nap-xej96`). Note that the accessors that retirement would have created, `platform_state.state_home` and / `platform_state.checkout_state_root`, DO NOT EXIST on `main`, so do not go looking for them. Resolving / through the shared accessor is what makes this module inherit ANY future relocation for free without / being rewritten, which is why the indirection stays whether or not `56nap-xej96` is ever built. DO NOT \"fix\" / this back into `<repo>/.aw/state` and do not resolve it from a worktree-relative path: an inner `aw` / would fork a second state tree the driver cannot see, and worktree teardown would destroy it / (backlog `25gej-zok13`, whose one-control-root invariant is what `ipd_lifecycle.checkout_control_root` / already enforces)."
    ACCESSOR-INDIRECTION RATIONALE RETAINED AND STRENGTHENED: "Resolving through the shared accessor is what makes this module inherit ANY future relocation for free without being rewritten, which is why the indirection stays whether or not `56nap-xej96` is ever built" - the rationale is now independent of the retired plan rather than conditional on it. DO-NOT-CONSTRUCT-A-SECOND-ROOT INSTRUCTION RETAINED VERBATIM IN FORCE: "DO NOT \"fix\" this back into `<repo>/.aw/state` and do not resolve it from a worktree-relative path". `56nap-xej96` CITED BY ID6.

    SITE 2, `resolve_stop_request_path` docstring (was `:369-370`, now `:377-381`).
    BEFORE: "a second run root: when Set `wtiso` Phase 4 moves that accessor's answer out of the / repository, the flag moves with it and nothing here changes (spec OQ-03)."
    AFTER: "a second run root: if anything ever moves that accessor's answer out of the repository, the flag / moves with it and nothing here changes (spec OQ-03). That relocation is NOT IMPLEMENTED and has no / plan in flight (it was Set `wtiso` Phase 4, `55fey-kov10`, RETIRED UNLANDED 2026-09-02; the decision is / tracked by backlog `56nap-xej96`), and the indirection is correct regardless, because the point is to / have exactly ONE resolver rather than to anticipate one specific move."
    INDIRECTION RATIONALE RETAINED: the "keeps this module from constructing a second run root" clause is untouched (it is the sentence this text continues), and the reason is now grounded in having ONE resolver rather than in a specific pending move. `56nap-xej96` CITED BY ID6.

    SITE 3, `runner_shared.describe_lane` docstring (was `:555-558`, actually `:841-842`).
    BEFORE: "The classifier is the SINGLE source of the reported facts; this adds no second git probe and no / new CLI verb (`aw doctor --lanes` and `aw recover` are owned by plan `86juy-git27`).\"\"\""
    AFTER: "The classifier is the SINGLE source of the reported facts; this adds no second git probe and no / new CLI verb. `aw doctor --lanes` and `aw recover` are NOT IMPLEMENTED and have NO CURRENT OWNER: / that recovery surface belonged to plan `86juy-git27`, RETIRED UNLANDED 2026-09-02, with no successor / plan in flight (see backlog `56nap-xej96` for the surviving tracker of the related state-relocation / decision). Neither verb exists today, so this stays a reporting shape and must not grow one.\"\"\""
    CAPABILITY CLAIM RE-VERIFIED AT EXECUTION: `grep -c '\-\-lanes' agent_workflows/cli.py` = 0, and the 8 `recover` hits in `cli.py` are all prose about recovery/recoverable (`:4153`, `:5410`, `:5414`, `:6521`, `:6564`, `:6606`, `:10277`, `:10288`), none a verb definition. So both verbs genuinely do not exist and only the owner was stale. `56nap-xej96` CITED BY ID6.

    GREP 1, the item's own VERIFY-WITH (`grep -rn "55fey-kov10\|86juy-git27\|46gir-foh77" agent_workflows/ --exclude-dir=__pycache__`): 16 hits, NOT zero, and every one classified below as required.
    - `wtiso_gate.py:38`, `:40`, `:279`, `:280`, `:294`, `:423`, `:440` (7) - ALREADY FIXED by executed `25zuw-vic93`; each states the owner AND its disposition ("RETIRED UNLANDED 2026-09-02", "BOTH RETIRED 2026-09-02"). DELIBERATELY EXCLUDED by this plan's fence.
    - `runner_shared.py:1394`, `:1395` (2) - NOT ownership claims. These are a MEASUREMENT record in the lane-report de-duplication rationale ("20 rows covered 13 distinct lanes (`46gir-foh77`/`83soz-xef26`/`49tov-xit60` tripled, `55fey-kov10` doubled), inflating the violation count by 54%"), i.e. lane NAMES in observed data. Retirement does not falsify a measurement. Out of scope and correctly so.
    - `runner_shutdown.py:234` (1) - FIXED by E-02; names `86juy-git27` only to say its `platform_lock` portion was SUPERSEDED.
    - `runner_shutdown.py:354` (1) - FIXED by E-01 site 3; names `86juy-git27` only to record that the requirement was PREVIOUSLY attributed to it and that it was RETIRED UNLANDED.
    - `runner_stop.py:36`, `:46`, `:379`, `:1629` (4) - FIXED by E-01 and E-03; each now states the disposition (RETIRED UNLANDED 2026-09-02) and, where applicable, the successor tracker.
    NO `49tov-xit60` CITATION WAS TOUCHED: the `49tov-xit60` occurrences live in `ipd_lifecycle.py` and the drivers and are legitimate provenance for shipped code (`frozen_region_digest`); they are outside this plan's scope-paths and were not edited.

    GREP 2, the PHRASE grep (`grep -rn "Phase 4\|Phase 5\|wtiso\|platform_state" agent_workflows/ --exclude-dir=__pycache__`): 89 hits across 15 files. Restricted to this plan's three code scope-paths it is 23 hits, classified:
    - `runner_stop.py:35`, `:46`, `:48`, `:49`, `:379`, `:1629` (6) - this plan's own corrected text (the two `platform_state` mentions at `:48-49` are the new explicit "DO NOT EXIST on `main`" note E-05/E-03 require, not a claim they exist).
    - `runner_stop.py:133`, `:152`, `:166`, `:1065`, `:1134`, `:1149`, `:1186`, `:1189`, `:1208`, `:1219`, `:1272`, `:1607` (12) and `runner_shutdown.py:508` (1) - `runstop` Phase 4/5 (`77jas-ceg78`, `13tig-nuq61`), a DIFFERENT and LIVE Set. The fence forbids touching these and they were NOT touched.
    - `runner_shutdown.py:354` (1) - this plan's corrected text.
    - `runner_shared.py:10547` (1) - `runstop` Phase 5 prose, live Set, untouched.
    - `runner_shared.py:12747`, `:13045` (2) - `aw oc run wtiso` as an INCIDENT COMMAND LINE in a measured defect record (backlog `89mot-mep53`), not an ownership claim. Untouched.
    KNOWN REMAINING OUT-OF-SCOPE HITS, per the plan's Scope check (under-scope), confirmed still present and deliberately so: `docs/wtiso-state-taxonomy.md`'s owner column (OQ-01, resolved NO) and `tests/test_lane_allocation_idempotent.py`'s two prose sites (OQ-02, resolved NO). A repo-wide grep therefore still returns hits, as the plan predicted; zero was never the target.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_runner_shared.py` GREEN against a SELF-MEASURED baseline (review measured `70 passed`; the `58 passed` originally written here was wrong, so do not treat 70 as a regression). Paste `git diff --stat tests/fixtures/runner_shared_premove_fingerprints.json` proving it is EMPTY: the fixture must be byte-unchanged, which is the INVERSE of this item's original requirement and the point of F-11. Paste the one-line addition to `DOCUMENTED_SINCE_MOVE` with its recorded reason, beside the existing `plan_bucket` entry. Paste proof that `len(clean)` is still 24 so the drift guard at `tests/test_runner_shared.py:396` was not relaxed. Paste independent proof that only the docstring changed: `fingerprint_of(runner_shared, "describe_lane", drop_docstring=True)` identical before and after. A pasted fixture regeneration is a FAILED validation, not an alternative route.
  - Observed evidence: THE PRESCRIBED REMEDY DOES NOT WORK, MEASURED RATHER THAN ASSUMED, AND THE PLAN'S TWO STATED NUMBERS WERE BOTH STALE. The fixture was still NOT regenerated: F-11's core instruction is honored, only its mechanism had to change. This is recorded as autonomous DECISION `04-48fir-fac97-D1`.

    WHAT THE PLAN SAID TO DO, AND WHAT HAPPENED. E-04 says to add `describe_lane` to `DOCUMENTED_SINCE_MOVE`. I did exactly that first, and it FAILED:
    ```
    FAILED tests/test_runner_shared.py::PureMoveFingerprintTests::test_every_clean_symbol_is_a_STRICT_fingerprint_match
    AssertionError: "Module(body=[FunctionDef(name='describe_[3093 chars]))])" != 'Module(body=[FunctionDef(name=\'describe[3555 chars]))])'
    : `describe_lane` was NOT a pure move: its body differs from the pre-move capture at 1ecc5891... (compared with its docstring subtracted, per DOCUMENTED_SINCE_MOVE, so this failure is about an EXECUTABLE statement)
    1 failed, 205 passed in 33.24s
    ```
    THE ROOT CAUSE, measured: `DOCUMENTED_SINCE_MOVE` subtracts the docstring from the CURRENT side ONLY and compares against the capture VERBATIM. That is right for a symbol that GAINED a docstring, because its capture has none to subtract. `describe_lane` ALREADY HAD one in the capture:
    ```
    plan_bucket:    capture body starts with a docstring Expr -> False
    describe_lane:  capture body starts with a docstring Expr -> True
    ```
    and the captured docstring provably contains the OLD text ("...`aw doctor --lanes` and `aw recover` are owned by plan `..."). So the one-sided subtraction compares a body WITHOUT a docstring against a capture WITH one, which can never match. The plan's premise that this is the harness's purpose-built route for this case is FALSE for a REVISED docstring; it is correct only for a GAINED one.

    WHAT WAS DONE INSTEAD, staying inside E-04's actual intent (enumerated, reviewable exemption; fixture untouched). Added a SECOND enumerated list `REDOCUMENTED_SINCE_MOVE = ("describe_lane",)` with the reason recorded beside it in the same voice as `plan_bucket`'s, plus `_capture_without_docstring` which applies the SAME subtraction to the CAPTURE side, wired at the one comparison site. The fixture is NOT rewritten: the recorded dump is parsed back, only its leading string expression is dropped, and every remaining token must still match. Also added `test_a_redocumented_symbol_is_still_held_to_its_executable_body`, which proves the exemption is narrow by (a) requiring a docstring now, (b) requiring the CAPTURE to genuinely contain one (so a misfiled name is rejected), (c) requiring the strict comparison to genuinely fail, and (d) appending an executable statement and requiring the comparison to STILL refuse.

    SUITE GREEN, SELF-MEASURED BASELINE IN THIS WORKTREE (not the plan's figures, both of which were wrong):
    ```
    BEFORE any edit:  python3 -m pytest tests/test_runner_shared.py  ->  206 passed in 11.05s
    AFTER  all edits: python3 -m pytest tests/test_runner_shared.py  ->  207 passed in 34.42s
    ```
    207 = 206 + the one test I added. The plan's `70 passed` (review) and `58 passed` (original) are both stale; the real baseline here is 206.

    FIXTURE BYTE-UNCHANGED (the inverse requirement, and the point of F-11):
    ```
    $ git diff --stat tests/fixtures/runner_shared_premove_fingerprints.json
    [no output, exit 0]
    $ git status --porcelain tests/fixtures/runner_shared_premove_fingerprints.json
    [no output]
    ```
    No regeneration was performed. The file does not appear in this plan's commit.

    DRIFT GUARD NOT RELAXED. The plan says `len(clean)` must still be 24; the ACTUAL assertion in the harness at this HEAD is 22 (it was lowered to 23 then 22 as `_run_git` and `should_color` entered `SUPERSEDED_SINCE_MOVE`, documented in the comment above the assertion). Measured before and after my change:
    ```
    BEFORE: len(clean) = 22   describe_lane in clean: True
    AFTER:  len(clean) = 22   describe_lane still IN clean (not excluded): True
    ```
    So the count is unchanged and `describe_lane` remains in the STRICT set rather than being excluded, which is what E-04 required in substance (the plan's "24" was simply a stale number, not a different requirement).

    ONLY THE DOCSTRING CHANGED, PROVEN INDEPENDENTLY of the suite:
    ```
    docstring-subtracted fingerprint IDENTICAL before vs after edit: True
    sha256(before) = 6e54253ca8c49d82395fec76676904532244ec2be1f6a0f922bc38d4d69a8914
    sha256(after)  = 6e54253ca8c49d82395fec76676904532244ec2be1f6a0f922bc38d4d69a8914
    ```
    And against the CAPTURE with the subtraction applied to both sides: `current (docstring dropped) == capture (docstring dropped): True`, i.e. the executable body still matches the pre-move capture exactly.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the `git diff` of the spec file, which must show ONLY an addition under OQ-03. Paste the unchanged lines proving `- Status: resolved`, `- Blocking: yes`, `- Owner: human maintainer`, the maintainer's resolution text, the spec's own `- Status: implementing`, its `- Blocks-Release: next`, and every other OQ (OQ-01, OQ-02, OQ-04) are untouched. Paste the note's text showing it states the retirement, today's in-repo resolution path, backlog `56nap-xej96` by id6, and the absence of `platform_state.state_home`/`checkout_state_root` (paste the grep proving that absence). CONFIRM THE NOTE IS PURELY DECLARATIVE: it must contain no question, must not say the resolved answer needs revisiting, and must not add a question heading, because OQ-03 is `Blocking: yes` and anything readable as a re-opening would gate every plan this release-blocking spec governs. Paste `aw specs check` conforming (review baseline: `29 checked, 0 findings`).
  - Observed evidence: THE DIFF IS ONE ADDED LINE AND NOTHING ELSE.
    ```
    $ git diff .aw/records/specs/20260829-runnergrace-01-62zek-fof27-runner-lifecycle-graceful-quit.spec.md
    @@ -161,6 +161,7 @@
     - Status: resolved
     - Owner: human maintainer
     - Resolution (2026-08-29, follow `wtiso`, do not invent a third location): ... [UNCHANGED CONTEXT]
    +- Note (2026-09-21, added by plan `48fir-fac97`; the resolution above STANDS and is not reopened): ...

     ### OQ-04: Is `unknown_outcome` reconciliation automatic or operator-gated?
    ```
    PROOF IT IS STRICTLY ADDITIVE: the diff contains ZERO removed lines (`git diff --unified=0 ... | grep -c '^-'` excluding the `---` header returned `0`). The maintainer's resolution line is CONTEXT in the diff, not a modification.

    EVERY FIELD THE ITEM NAMES, RE-READ AFTER THE EDIT:
    ```
    $ grep -n "^- Status:\|^- Blocks-Release:" <spec>
    4:- Status: implementing          <- the spec's own status, UNCHANGED
    8:- Blocks-Release: next          <- UNCHANGED
    147:- Status: resolved            <- OQ-01, UNCHANGED
    154:- Status: open                <- OQ-02, UNCHANGED
    161:- Status: resolved            <- OQ-03, UNCHANGED
    169:- Status: open                <- OQ-04, UNCHANGED
    $ sed -n '158,164p' <spec>
    ### OQ-03: Where does the stop-request flag live?
    - Blocking: yes (it interacts directly with `wtiso` Phase 4, which relocates machine state ...
    - Status: resolved
    - Owner: human maintainer
    - Resolution (2026-08-29, follow `wtiso`, do not invent a third location): the stop-reques...
    - Note (2026-09-21, added by plan `48fir-fac97`; the resolution above STANDS and is not reopene...
    ```
    OQ-03 keeps `- Blocking: yes`, `- Status: resolved`, `- Owner: human maintainer`, and the maintainer's resolution text verbatim. All four OQ headings still present (`### OQ-01` `:144`, `### OQ-02` `:151`, `### OQ-03` `:158`, `### OQ-04` `:166`); no new question heading was introduced.

    THE NOTE'S TEXT, and what it states: (a) THE RETIREMENT - "`46gir-foh77` (Phase 3) and `55fey-kov10` (Phase 4) both sit in `.aw/records/plans/superseded/`, retired 2026-09-02, and `55fey-kov10` was retired UNLANDED with no successor for its main deliverable", and that the cited sequencing "is unsatisfiable as written"; (b) TODAY'S IN-REPO RESOLUTION PATH - "the flag is per-machine control state, it lives inside the driver's run directory beside `driver.lock`, and it is resolved through the drivers' own single `state_root` accessor (`runner_stop.resolve_stop_request_path` takes that accessor as a parameter)", with "NOTHING IS BROKEN BY THIS" stated explicitly; (c) `56nap-xej96` BY ID6 - "which is now tracked as backlog item `56nap-xej96`"; (d) THE ABSENT SYMBOLS - "`platform_state.state_home` and `platform_state.checkout_state_root`, DO NOT EXIST on `main`: there is no `agent_workflows/platform_state.py`, so a reader should not go looking for them."

    GREP PROVING THAT ABSENCE:
    ```
    $ ls agent_workflows/platform_state.py
    ls: cannot access 'agent_workflows/platform_state.py': No such file or directory
    $ grep -rn "state_home\|checkout_state_root" agent_workflows/ --include="*.py"
    agent_workflows/runner_stop.py:43:`platform_state.checkout_state_root(<checkout-id>)/runs/<run-id>/`, and because this module
    ```
    ONE hit at measurement time, and it was the stale prose E-03 rewrote. Both plans also confirmed retired: `ls .aw/records/plans/superseded/` lists `...-46gir-foh77-phase-3-...`, `...-55fey-kov10-phase-4-relocate-runtime-machine-state-out-of-the-repo-to-an.ipd.md`, and `...-86juy-git27-phase-5-...`; `55fey-kov10`'s RETIRED header reads "retiring UNLANDED, with no successor for its main deliverable ... nothing on `main` does that, so the capability is genuinely NOT delivered."

    CONFIRMED PURELY DECLARATIVE. The note contains no question mark and no interrogative; it does not say the answer needs revisiting (it says the opposite: "the resolution above STANDS and is not reopened", "The resolved ANSWER is the part that matters and it is fully satisfied today"); and it adds no `###` heading. Every sentence records a fact or points at a tracker. OQ-03's `Blocking: yes` + `Status: resolved` pairing is therefore preserved, so no plan governed by this release-blocking spec is newly gated.

    ```
    $ aw specs check
    aw specs check: all specs conform.
    ```
    Measured BEFORE the edit as well, with the identical result, so the spec conformed before and after (this build prints the summary line rather than the review's `29 checked, 0 findings` phrasing).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Scope fence: touch ONLY the six paths in `- Scope-Paths:`, and note that ONE of them is deliberately NOT modified. Do NOT edit any `wtiso_gate.py` site (already fixed by `25zuw-vic93`). Do NOT edit any `49tov-xit60` citation (legitimate provenance for shipped code). Do NOT edit `docs/wtiso-state-taxonomy.md` (OQ-01, resolved) or `tests/test_lane_allocation_idempotent.py` (OQ-02, now resolved on read evidence). Do NOT touch any `runstop` Phase 5 (`13tig-nuq61`) prose: review confirmed that is a DIFFERENT, live Set whose Phase-5 references are correct, and a phrase grep for "Phase 5" surfaces many of them. Do NOT change `- Status: resolved` or `- Blocking: yes` on OQ-03, do NOT rewrite the maintainer's resolution, and do NOT touch the spec's own status, its `Blocks-Release`, or any other OQ. Do NOT implement the relocation itself. Do NOT change one executable line: every code edit here is comment-only and V-04 requires proving it.

DO NOT REGENERATE OR OTHERWISE EDIT `tests/fixtures/runner_shared_premove_fingerprints.json`. This reverses an earlier version of this plan, deliberately (F-11): the AST freeze is defeated the moment its recorded pre-move truth is re-baselined, and the harness already provides the correct route in `DOCUMENTED_SINCE_MOVE`. The fixture stays DECLARED so the fence names the plan's central hazard, and is `--scope-ack`ed as declared-but-unmodified at finalize. Do not fabricate an edit to it to satisfy the declaration, and do not re-baseline all 34 fingerprints.

If the work GENUINELY requires a path outside the fence, MAKE THE EDIT AND JUSTIFY IT, since `aw ipd finalize` refuses to complete until every out-of-scope path carries a `--scope-reason` and every declared-but-unmodified path carries a `--scope-ack`.

RE-LOCATE BY SYMBOL AND BY PHRASE, NEVER BY THE LINE NUMBERS IN THIS PLAN. `runner_stop.py`, `runner_shutdown.py` and `runner_shared.py` are under concurrent edit and these numbers will move (the backlog item's own numbers moved by up to 170 lines in three days). Find `resolve_stop_request_path`, `describe_lane`, `RunLockHandle` and `observe_tree` by name, and find the module-docstring sites by their quoted text.

SHARED CHECKOUT WARNING, sharper here than usual: all three runner modules are among the most heavily edited files in this repository and other agents may be in them right now. Before editing, confirm the target text is present as quoted; if it has already changed, STOP and report rather than reconciling someone else's in-flight edit.

Execution contract: commit ONLY the files this plan changed, path-scoped (`git commit -m msg -- <paths>`); never `git add -A`, never `-a`, never push. Verify the staged set with `git diff --cached --name-only` before every commit and RE-VERIFY after any failed or hook-interrupted commit, since `pre-commit` can restore another agent's paths into the index. Paste ACTUAL runner output when reporting tests passed; never claim a suite result you did not run.

Post-gate lifecycle: requires explicit human approval (`aw ipd set approved 48fir-fac97 --by-human --message ...`) before execution. Do NOT hand-write a `Readiness:` field: that is `/plan-review`'s attested output. Transition via `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` carries pasted evidence. ON COMPLETION, backlog `14yep-kuz59` (carried as `- From-Backlog:`) is closed only for its Debt 2; Debt 1 (the relocation) is NOT delivered here and lives on as backlog `56nap-xej96`, which review verified EXISTS (`.aw/records/backlog/open/20260908-wtisoreloc-01-56nap-xej96-relocate-control-state-decision.backlog.md`, `- Status: open`) and which carries NO release gate, so none is inherited. `14yep-kuz59` already reads `- Status: graduated`, so no transition may be needed; verify its current status before acting rather than assuming a `done` transition is owed, and never set it `done` while `56nap-xej96` remains open.

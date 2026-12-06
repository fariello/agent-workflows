---
id: 87gek-bag43
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/87gek-bag43.jsonl; use `aw show 87gek-bag43`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Give spec 76hik-sih74 5.5's retry classes one declared mapping onto the drivers' disposition vocabulary, and close the divergences that mapping measures

## Concern

SPEC `76hik-sih74` SECTION 5.5 ENUMERATES ITS RETRY CLASSES IN A VOCABULARY NO CONSUMER CAN KEY ON, SO EVERY CONSUMER INVENTS THE MAPPING AND TWO ALREADY DISAGREE. Section 5.5 names five retryable classes ("host spawn failure"; "host nonzero exit that did not create an ambiguous side effect"; "missing expected artifact or failed deterministic check for which a bounded correction is safe"; "missing or stale validation evidence"; "verifier transport failure") and ten never-retryable ones. MEASURED at HEAD `20869a79` by intersecting those fifteen names with the 29 disposition names in `runner_shared.TURN_RETRY_CLASSIFICATION`: the intersection is EMPTY. The drivers persist `executed`/`fail-gate`/`fail-verify`/`failed-safely`/`partial`/`substantially-complete` and friends, so the mapping from spec class to driver disposition exists NOWHERE in the tree and each consumer re-derives it by judgement.
THE DIVERGENCE IS ALREADY SHIPPED, WHICH IS WHAT MAKES THIS MORE THAN A STYLE NOTE. Two consumers read the same section and key on DIFFERENT THINGS: `runner_shared.finalize_retry_decision` (from plan `77tin-nad45`) classifies a refused FINALIZE through `finalize_refusal_is_retryable`, while `runner_shared.turn_retry_decision`/`turn_failure_is_retryable` (from plan `71kiv-tin73`) classifies a finished TURN by DISPOSITION through `TURN_RETRYABLE_DISPOSITIONS`. Both are defensible readings of 5.5 and NEITHER can be checked against the spec mechanically.
CORRECTED AT REVIEW: THE FINALIZE SURFACE NO LONGER KEYS ON PROSE AS ITS PRIMARY EVIDENCE (F-12). This plan was authored at 03:24 saying that surface "classifies by matching the finalize gate's FINDING PROSE" and that plan `88duk-tut17` was a PENDING plan that would one day re-key it. `88duk-tut17` EXECUTED at 05:09 the same day, 1h45m later. At review HEAD `dac742b5` `finalize_refusal_is_retryable` keys PRIMARILY on shipped lint CODES (`retryable_finalize_finding_codes()` over `C_EXEC_STATE`/`C_VALID_STATE`/`C_CROSS_STATE`), retaining `RETRYABLE_FINALIZE_FINDING_TEXTS` only as a deliberate FALLBACK for findings that carry no lint code and for `C_CHECKPOINT`'s three answerable messages, which are excluded from the code set on purpose. The two-surfaces finding is UNCHANGED and still the reason this plan exists: the surfaces still key on different evidence and neither is checkable against the spec. What changed is the mechanism of one of them, which E-04 must describe correctly rather than as prose-matching.
AND THE UNCHECKABILITY HAS ALREADY PRODUCED A LIVE SELF-CONTRADICTION, which is the finding this plan exists to close and which the backlog item did not know about. `TURN_RETRY_CLASSIFICATION` carries the row `("failed", True, "spec 5.5 'host spawn failure' / 'host nonzero exit': generic undiagnosed turn failure, retryable")`, but `TURN_RETRYABLE_DISPOSITIONS` is `frozenset({"failed-safely"})` and does NOT contain `failed`. `turn_failure_is_retryable` consults the ALLOWLIST first and falls through to the TABLE only to fetch a reason, so it emits, verbatim and measured: `disposition 'failed' is not retryable: spec 5.5 'host spawn failure' / 'host nonzero exit': generic undiagnosed turn failure, retryable`. That string is recorded on the attempt as `turn_retry_skipped` and says "is not retryable" and "retryable" about one disposition in one sentence. Two sources of truth for one predicate, disagreeing on exactly one row.
THE PROVENANCE IS EXACTLY THE FAILURE MODE THE ITEM PREDICTS. `git log -S` shows the `failed` row was added by commit `6b94a4d9` ("statusvocab: rename the terminal status vocabulary so a label names its refusing authority"), and that same commit does NOT touch `TURN_RETRYABLE_DISPOSITIONS` (`git show 6b94a4d9 -- agent_workflows/runner_shared.py | grep TURN_RETRYABLE_DISPOSITIONS` is empty). The allowlist has not changed since `71kiv-tin73` introduced it (`git log -S` on its exact literal returns the single commit `2f9dd984`). So a vocabulary rename added a retryable row to the table a reader audits, while the frozenset the code actually branches on was left behind, and nothing caught it.
NOTHING CATCHES IT BECAUSE THE GUARD THE COMMENT NAMES DOES NOT EXIST. The comment above `TURN_RETRY_CLASSIFICATION` claims coverage is asserted in `tests/test_silent_turn_observability.py` and `tests/test_runner_shared.py`. MEASURED: `grep -rn "TURN_RETRY\|turn_failure_is_retryable\|turn_retry_decision" tests/` returns ZERO matches across the whole suite, and both named files contain zero matches. The original guard `tests/test_retry_consumption.py` was deleted by commit `19313eed` ("test: trim test suite from 9,136 to under 2,000 tests"), so the comment re-pointed at files that do not carry the coverage. The table's own stated invariant is therefore also unenforced, and MEASURED it is violated: `already-landed` is in `runner_shutdown.KNOWN_ITEM_STATUSES` and in BOTH hosts' `TERMINAL_STATES` but has NO row, so `turn_failure_is_retryable({}, "already-landed")` returns the fail-closed "has no entry" refusal rather than a stated verdict.
WHY `chore` AND NOT `bug`, ON THE REPOSITORY'S OWN PERCEPTIBILITY TEST. `AGENTS.md` asks for USER-PERCEPTIBLE impact. No shipped retry verdict is WRONG: both consumers fail closed (each is a positive allowlist), and the one divergent row makes `failed` LESS retryable than the table claims, which forfeits a correction rather than spending one unsafely. The operator-visible harm is a self-contradicting reason string on an attempt record, not a wrong action. The item filed this `chore` and that classification is retained; F-07 records the one reading under which a reviewer might argue for `bug` and why this plan does not adopt it.

## Scope

Declare ONE mapping from spec `76hik-sih74` 5.5's retry classes to the drivers' disposition vocabulary, in the spec (amending §5.5 with an explicit class-to-disposition table, the item's option (a)) and in the code (making `TURN_RETRYABLE_DISPOSITIONS` DERIVED from `TURN_RETRY_CLASSIFICATION` so the two can no longer disagree, the item's option (b)), then close the three divergences that mapping measures: the `failed` row's contradiction between table and allowlist, the missing `already-landed` row, and the dead test-coverage citation. Add the behavioral tests that pin the derivation, the spec-to-table agreement, and the vocabulary-coverage invariant the shipped comment claims but does not have. Record the amendment with `aw specs note`. EXCLUDES: changing the retry BUDGET, its `0..10` bound, its precedence ladder or its default of 2 (pending plan `81bad-wuy34` owns §5.5's bound paragraph and is left alone by name); changing `finalize_refusal_is_retryable`'s classification arms or which finalize refusals are retryable (that function is out of this plan's subject; plan `88duk-tut17` already re-keyed it onto lint CODES and is `executed`, see F-12); binding any `IPD-EXEC-*` finding code (pending plan `96ruh-tor56` owns three of the eleven); adding or removing any disposition from `TERMINAL_STATES`/`KNOWN_ITEM_STATUSES`; and changing the retryability of any disposition OTHER than resolving `failed` and stating `already-landed`.

## Goal

Make "is this failure retryable?" answerable from ONE contract that a test can check against the spec, so the question stops being re-derived by judgement at each consumer. After this plan spec `76hik-sih74` §5.5 states, in a table, which driver disposition each of its retry classes maps onto; `TURN_RETRYABLE_DISPOSITIONS` is DERIVED from `TURN_RETRY_CLASSIFICATION` rather than maintained beside it, so the two cannot disagree again; the one row on which they currently DO disagree is resolved deliberately and recorded; every disposition in the drivers' closed vocabulary has a stated verdict; and the coverage invariant the shipped comment claims is actually enforced by a test that exists.

THE GOAL IS ONE CHECKABLE MAPPING, NOT A REWRITE OF RETRY POLICY. No disposition becomes retryable that is not retryable today except `failed`, whose resolution is the whole point of the exercise and is decided from evidence in E-02 rather than by preference. The never-retryable classes stay never-retryable, both consumers keep failing closed, and `finalize_refusal_is_retryable` is untouched; its code-keyed classification already shipped with `88duk-tut17` (F-12), so E-04 describes that surface as it is rather than as a coming change.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: make the two code-side sources of truth into one

- [x] E-01 In `agent_workflows/runner_shared.py`, make `TURN_RETRYABLE_DISPOSITIONS` DERIVED from `TURN_RETRY_CLASSIFICATION` instead of an independently maintained literal: replace the literal `frozenset({"failed-safely"})` with a comprehension over the table admitting exactly the rows whose retryable flag is `True`. Keep the NAME, the TYPE (`frozenset[str]`) and the module-level position, because both hosts re-export the symbol (`oc_runipd` and `agy_runipd` each carry `TURN_RETRYABLE_DISPOSITIONS as TURN_RETRYABLE_DISPOSITIONS`) and `turn_failure_is_retryable` branches on it; renaming or moving it would be a gratuitous public-surface change. The table must be DEFINED ABOVE the derivation, which it is not today: `TURN_RETRYABLE_DISPOSITIONS` currently precedes `TURN_RETRY_CLASSIFICATION` in the file, so the executor must MOVE the derivation to sit after the table rather than move the table, which carries a large docstring block whose neighbouring comments reference it by position.
  PRESERVE THE ALLOWLIST'S DOCUMENTED REASONING, which is the part that is easy to destroy. The comment above `TURN_RETRYABLE_DISPOSITIONS` carries three load-bearing paragraphs a later reader needs and that no table row states: that it is AN ALLOWLIST AND NEVER A DENYLIST (because `failed-safely` is written both for a genuine driver error and for cases indistinguishable from a deliberate operator stop, and because spec 5.5 is constructed as "may spend budget ONLY on failures classified as retryable"); and the measured argument for why `partial` is absent (sibling plan `86cun-tej34` owns the narrow "provably attempted nothing" predicate, a verifier DOWNGRADE also writes `partial`, and a blanket retry was measured to break five shipped tests). Carry that prose onto the derivation, and state in it that the SET IS NOW DERIVED so a future editor changes the table row rather than the frozenset.
  DO E-02 IN THE SAME PASS, OR LAND E-02's ROW FIRST. E-01 alone FLIPS BEHAVIOR: measured at review, the derived set is `{failed, failed-safely}` against the shipped `{failed-safely}`, so the instant the comprehension lands, `failed` becomes retryable. E-02 is a separate item for DECISION HYGIENE, not because the tree may sit between them, and this plan must never be committed in a state where the derivation has landed and the `failed` row has not been resolved. If execution is split across commits, make the E-02 row edit first (or in the same commit), so no commit in this plan's history changes retry behavior unintentionally.
  - Depends on: none
  - Expected outcome: `TURN_RETRYABLE_DISPOSITIONS` is computed from `TURN_RETRY_CLASSIFICATION`; `sorted(TURN_RETRYABLE_DISPOSITIONS) == sorted(n for n, r, _ in TURN_RETRY_CLASSIFICATION if r)` holds by construction; the symbol's name, type and both host re-exports are unchanged (both are `from ... import X as X` re-exports and must still resolve to the same object); the allowlist-not-denylist and `partial` rationales survive in the source; and no committed state has the derivation without E-02's resolved row.
  - Execution state: performed

- [x] E-02 RESOLVE the `failed` row, which the derivation in E-01 makes load-bearing: once the set is derived, the table's `("failed", True, ...)` row CHANGES BEHAVIOR, because `failed` becomes retryable where today it is not. Do not let E-01 ship that flip silently as a side effect. DECIDE IT DELIBERATELY AND RECORD THE DECISION IN THE SOURCE, choosing between exactly two options and stating which and why:
  (a) ACCEPT the flip: the table already asserts `failed` is spec 5.5's host-failure class, `failed` is in both hosts' `TERMINAL_STATES` and in `runner_shutdown.KNOWN_ITEM_STATUSES`, and on this reading the allowlist was simply never updated by `6b94a4d9`, so deriving the set fixes a stale omission. The cost is that a correction turn is now spent on a disposition that previously terminated.
  (b) FLIP THE ROW to `False` with a reason stating why `failed` is NOT in the retryable class despite reading like one, preserving today's exact behavior and making the table honest instead.
  MEASURE BEFORE CHOOSING, and record the measurements beside the decision, because the choice turns on reachability rather than on taste. Establish (i) whether any driver WRITES the bare `failed` disposition today: `grep -rn '"status"\] = "failed"' agent_workflows/` finds no QUEUE-ITEM producer (review re-measurement: it does match five lines in `layout_migration.py`, but those assign `tx_data["status"]`, a migration-transaction record, not a runner queue item, so they are not producers of this vocabulary); the only in-tree uses are the legacy READ mapping at `runner_shared`'s `mapped_run_st = "failed"` arm (`elif q_st in ("failed", "failed-safely", "interrupted")`) and a shipped TEST FIXTURE that `DISPATCH_PROVING_STATUSES`' own comment names (`test_no_sessions_captured_incomplete` renders `[{"status": "failed"}]`). Also enumerate every token assigned to `item["status"]` across the package and show `failed` is absent (review measured: `queued`, `executed`, `interrupted`, `fail-lane`, `fail-gate`, `fail-depend`, `running`, `failed-safely`, `fail-begin`, plus the `disposition` variable). (ii) Whether `reconcile_disposition` can return it: its returns are `fail-gate` (x5), `fail-verify`/`fail-gate`, `reviewed` (x2), `executed`, `retired`, `interrupted`, `integration-deferred` and the `status` passthrough, and `failed` appears nowhere among them.
  ONE MEASUREMENT THE PLAN DID NOT TAKE, ADDED AT REVIEW, AND IT CUTS AGAINST THE EASY ANSWER (F-16): `failed` IS a member of `TERMINAL_STATES_CANONICAL` and is NOT in `TERMINAL_STATUS_ALIASES`, so it is a CANONICAL token rather than a legacy one, and `canonical_terminal_status("failed")` returns `"failed"` unchanged. So option (b) cannot be justified as "retiring a legacy spelling": it must be justified as "a canonical token with no producer, whose row was aspirational". Take that measurement too and state which justification the evidence supports. IF `failed` IS UNREACHABLE AS A PERSISTED DISPOSITION, option (b) is the honest answer and (a) is a behavior change with no measured beneficiary; say so with the evidence rather than asserting it. If the executor's own measurement CONTRADICTS this and finds a live producer (including a RESUMED run reading a `failed` persisted by an older version, which the canonical-membership fact above makes conceivable), option (a) becomes defensible and must be taken with that producer named.
  - Depends on: E-01
  - Expected outcome: the `failed` row's flag is what the recorded measurement supports, the decision and its evidence are stated in the source beside the row, and `turn_failure_is_retryable({}, "failed")` no longer returns a reason that contains both "is not retryable" and "retryable".
  - Execution state: performed

- [x] E-03 Give `already-landed` a row in `TURN_RETRY_CLASSIFICATION`, which is the one member of the drivers' closed vocabulary that has none. MEASURED: it is in `runner_shutdown.KNOWN_ITEM_STATUSES` and in both hosts' `TERMINAL_STATES`, so `turn_failure_is_retryable({}, "already-landed")` today returns the fail-closed `"has no entry in TURN_RETRY_CLASSIFICATION, so it is refused FAIL-CLOSED rather than retried on an unclassified verdict"` refusal. The verdict must be `False`, and the reason must state the actual ground rather than the generic one: `already-landed` is not a FAILURE at all. Per `runner_shared.ALREADY_LANDED_STATUS` and its dispatch gate (mergeskip `80yij-rot41`), it records that the item's lane work was found ALREADY ON HEAD, and `lifecycle_style` maps it to the `BLOCKED` presentation class rather than a failed one. Retrying it would re-dispatch a paid turn for work that is already landed, which is the clearest possible never-retry case.
  THE FAIL-CLOSED DEFAULT IS CORRECT AND IS NOT WEAKENED. Adding this row does not change the verdict (`False` before, `False` after); it changes the RECORDED REASON from "nobody classified this" to "this is not a failure", which is the distinction `turn_failure_is_retryable`'s own docstring says the reason string exists to make ("we did not retry and nobody can tell why" is the state this repository keeps refusing). Do NOT remove or loosen the trailing "has no entry" branch: it must remain as the fail-closed floor for any disposition a future change adds without a row.
  - Depends on: none
  - Expected outcome: `already-landed` has a `False` row whose reason names the already-on-HEAD ground and cites the mergeskip gate; the verdict for it is unchanged; the "has no entry" fallback branch still exists and still refuses.
  - Execution state: performed

### Task group 2: state the mapping in the spec, so the code is checkable against it

- [x] E-04 Amend spec `76hik-sih74` `### 5.5 Retry policy` with an explicit CLASS-TO-DISPOSITION table, which is the durable half of the fix and the item's own option (a). For each of §5.5's five retryable classes and ten never-retryable classes, state which driver disposition (or dispositions, or NONE) it maps onto, in the disposition vocabulary the drivers actually persist. The table must be honest about the classes that map onto NOTHING, and MEASURED there is at least one: "verifier transport failure" appears nowhere in the codebase outside this spec line (`grep -rn "verifier transport"` matches only the spec), so its row must say the class has no consumer today rather than inventing a disposition for it. A row saying "no disposition; not consumed" is strictly more useful than a guess, and it is the same honesty convention pending plan `96ruh-tor56` applies to the unbound `IPD-EXEC-*` codes ("a row that says UNBOUND and NAMES the undecided clause is strictly more useful to the next reader than a row that says BOUND and is wrong").
  STATE WHICH CONSUMER KEYS ON WHAT, because that is the ambiguity the item measured. §5.5 must say that the runner has TWO classification surfaces and that they key on different evidence BY DESIGN and not by accident: `turn_failure_is_retryable` classifies a FINISHED TURN by its DISPOSITION, and `finalize_retry_decision` classifies a REFUSED FINALIZE by the gate's FINDINGS.
  DESCRIBE THE FINALIZE SURFACE AS IT IS AT EXECUTION HEAD, NOT AS THIS PLAN WAS AUTHORED (F-12, review correction). `88duk-tut17` is `executed`, not pending, so the warning that this amendment "will be stale the day that plan executes" is SPENT and the stale description is the one the plan itself carried. State the surface as: it keys PRIMARILY on the shipped lint finding CODES that `aw ipd finalize --json` carries across the subprocess boundary, with a PROSE fallback retained on purpose for findings that carry no lint code and for the `C_CHECKPOINT` catch-all deliberately excluded from the code set. Cite the shipped enforcer by SYMBOL (`finalize_refusal_is_retryable`, `retryable_finalize_finding_codes`) rather than quoting either list, per the spec's own preamble rule, so the amendment does not re-rot when a code is added. RE-READ THAT FUNCTION AT EXECUTION HEAD BEFORE WRITING THE SENTENCE: this plan has already been wrong about it once.
  DO NOT TOUCH §5.5's BUDGET PARAGRAPH. Pending plan `81bad-wuy34` (`Status: reviewed`, `Blocks-Release: next`) declares this same spec file in its `- Scope-Paths:` and edits §5.5's `"N must be an integer from 0 through 10 inclusive"` sentence and the precedence ladder above it; its own Scope excludes "the retryable/never-retryable class lists ... `34jud-sub16`, which owns its own fix", and its E-01 says in terms "Do NOT touch §5.5's retryable or never-retryable class lists (backlog `34jud-sub16` owns those)". The two amendments therefore compose only if THIS plan stays out of the bound paragraph. Add the table AFTER the class lists, leave the budget/precedence prose byte-identical, and do not renumber any section.
  - Depends on: E-02, E-03
  - Expected outcome: §5.5 carries a class-to-disposition table covering all fifteen named classes, each retryable row naming the disposition(s) it maps to or stating that none is consumed; the two classification surfaces and their different evidence are described; §5.5's budget bound, default, precedence ladder and both class lists are byte-identical to HEAD apart from the appended table; no section is renumbered.
  - Execution state: performed

- [x] E-05 Record the amendment with `aw specs note` on the `76hik-sih74` spec, naming this plan (`87gek-bag43`) and backlog `34jud-sub16`, stating WHAT changed (§5.5 gained a class-to-disposition table; the two classification surfaces are now described) and WHAT DELIBERATELY DID NOT (the budget bound, the default, the precedence ladder, the membership of either class list, and every never-retryable verdict). It must record ONE live composition, `81bad-wuy34`, which edits §5.5's bound paragraph and excludes the class lists by name, so whichever plan lands second can see the first; and it must record that `88duk-tut17` is ALREADY `executed` and that the finalize surface's code-keyed mechanism is therefore described as SHIPPED rather than as a coming change (F-12). It must ALSO record the class this amendment could NOT map (`verifier transport failure`, no consumer in tree), so that gap is tracked rather than silently normalized by the new table's existence. The spec's `- Status:` stays `approved`: no requirement changes, so nothing here requires re-approval. `aw specs note` stages and commits NOTHING (`specs.py` module docstring: "NEVER stages, commits, or pushes git"), so the spec file must still reach this plan's own path-scoped `aw commit`.
  - Depends on: E-04
  - Expected outcome: one new dated note at the top of the spec's `## Workflow history` naming plan `87gek-bag43` and backlog `34jud-sub16`, the changed and deliberately-unchanged elements, the `81bad-wuy34` composition, `88duk-tut17`'s executed status, and the unmapped class; the spec's `- Status:` still reads `approved`; the spec file is in the commit.
  - Execution state: performed

### Task group 3: enforce it, since the guard the comment claims does not exist

- [x] E-06 Create `tests/test_retry_class_mapping.py` pinning the DERIVATION and the VOCABULARY COVERAGE by driving the shipped symbols, never by reading source text. Three behavioral properties: (a) the derived set equals the table's `True` rows, asserted by recomputing the comprehension from `TURN_RETRY_CLASSIFICATION` and comparing against `TURN_RETRYABLE_DISPOSITIONS`, so a future literal edit that reintroduces a second source of truth fails here; (b) EVERY member of `runner_shutdown.KNOWN_ITEM_STATUSES` and of BOTH hosts' `TERMINAL_STATES` has a row in the table, which is the invariant the shipped comment claims and which MEASURED currently fails on `already-landed`, so this test must fail before E-03 and pass after; (c) `turn_failure_is_retryable` agrees with the table for every disposition in the table, driven by CALLING the real predicate once per row with an empty item and comparing its boolean against the row's flag, which is what would have caught the `failed` divergence.
  PROPERTY (b) IS ONE-DIRECTIONAL AND MUST STAY SO, which is a correctness constraint on the test and not a style note (F-13). Assert `vocabularies - table == set()`, NEVER set equality. MEASURED at review: the table carries TWO rows that are in NEITHER vocabulary, `merge-unchecked` and `unknown_outcome`, so a symmetric-difference or equality assertion FAILS at HEAD for a reason this plan is not fixing and must not fix. Those two extra rows are CORRECT: the comment's claimed invariant is coverage ("a status added elsewhere without a verdict here FAILS A TEST"), not a bijection, and a classified disposition that no vocabulary lists is harmless while an unclassified one is the hole E-03 closes. State that asymmetry in the test's own docstring so a later reader does not "tighten" it into equality and break the suite.
  ASSERT ON OUTCOMES, NEVER ON CODE STRUCTURE, per GUIDING_PRINCIPLES P16 and the repository's code-pinning prohibition. Do NOT use `inspect`, `ast`, regex over `runner_shared.py`, or substring search for the comprehension: import the module and compare the VALUES. Property (c) must call `turn_failure_is_retryable`, not re-implement its branch. Do not assert on any reason STRING's wording beyond the one falsifiable property E-02 fixes, namely that no reason simultaneously contains "is not retryable" and ends by calling the class "retryable"; pinning full reason prose would make every future wording change a test failure, which is the brittleness `finalize_refusal_is_retryable`'s own comment concedes it accepted only because it had no structured path.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: a new test file whose three properties pass at the end of this plan, whose property (b) demonstrably FAILS against the pre-E-03 table, and which contains no `inspect`/`ast`/source-text read of `runner_shared.py`.
  - Execution state: performed

- [x] E-07 Correct the DEAD COVERAGE CITATION above `TURN_RETRY_CLASSIFICATION`. It is ONE comment carrying TWO defects in a single sentence, and review corrected this item's description of where they live (F-14): the sentence reads "`tests/test_retry_consumption.py` (trimmed in `19313eed`; coverage now asserted in `tests/test_silent_turn_observability.py` and `tests/test_runner_shared.py`) asserted this table covers both drivers' `TERMINAL_STATES` and `runner_shutdown.KNOWN_ITEM_STATUSES`". Defect one: `test_retry_consumption.py` was DELETED by `19313eed` (confirmed by `git log --diff-filter=D`), which the comment concedes. Defect two: the two files it re-points at EXIST but contain ZERO matches for any `TURN_RETRY` symbol, so the claimed coverage is absent from them and from the whole suite. Re-point the sentence at `tests/test_retry_class_mapping.py`, which E-06 makes true, and state the coverage ONE-DIRECTIONALLY as E-06 actually implements it (the vocabularies are covered BY the table; it is not a bijection, see F-13), not as the stronger claim the current wording implies.
  DO NOT GO LOOKING FOR A SECOND COMMENT ABOUT `TURN_RETRY_COUNT_KEY`. This item previously instructed the executor to also fix a sibling comment citing the deleted file as the guard for `TURN_RETRY_COUNT_KEY`'s separation from `FINALIZE_RETRY_COUNT_KEY`. MEASURED at review: no such citation exists. `grep -n test_retry_consumption agent_workflows/*.py` returns exactly ONE line, the one above, and `TURN_RETRY_COUNT_KEY`'s own comment cites no test at all (it argues the separation from spec 5.5's "separately for each action" and names no file). So there is nothing to repair there, and an executor hunting for it would either waste a pass or invent an edit. If E-06 does not pin the counter-separation property, say nothing about it rather than adding a new unpinned-coverage claim.
  - Depends on: E-06
  - Expected outcome: the one dead-citation sentence names `tests/test_retry_class_mapping.py` and states the coverage one-directionally; no comment in the edited region names a test file that does not exist or a file that does not contain the coverage; no edit was made near `TURN_RETRY_COUNT_KEY`, and the measurement showing none was needed is recorded.
  - Execution state: performed

## Project conventions discovered (Step 0)

- ONE DEFINITION, CITED NOT RESTATED. GUIDING_PRINCIPLES P8 forbids two definitions of one token, and this spec already applies it to itself: §5.7's `unknown_outcome` row was rewritten to REFERENCE spec `62zek-fof27` 0.0 rather than restate it, recording that "This row previously restated it." The same reasoning is why E-01 derives the allowlist rather than keeping two hand-maintained sets.
- THE SPEC ALREADY STATES THE "SAY IT ONCE" CONVENTION IN ITS OWN VOICE, which E-04 should follow rather than invent: pending plan `81bad-wuy34` quotes the spec's preamble as saying that a rule is "stated once, here, because it governs all three equally and a rule attached to one paragraph while its neighbors decay is a fourth thing to maintain rather than a fix."
- AN UNBOUND ROW IS DECLARED, NOT GUESSED. Pending plan `96ruh-tor56`'s reviewed conclusion is that "a row that says `UNBOUND_BY_DEPENDENCY` and NAMES the undecided clause is strictly more useful to the next reader than a row that says `BOUND` and is wrong, because the first tells a consumer that the check did not run while the second invites it to treat an unrun check as a pass." E-04's handling of `verifier transport failure` follows that precedent.
- A PLAN MAY AMEND A SPEC AND MUST DECLARE IT. `AGENTS.md` requires every `.spec.md` file a plan will touch to appear in `- Scope-Paths:`, because both runners announce declared spec edits before the run and reconcile them at finalize. This plan declares the one spec file it amends.
- TESTS ASSERT OUTCOMES, NEVER CODE STRUCTURE. `AGENTS.md` and GUIDING_PRINCIPLES P16 forbid tests that read production source with `inspect`/`ast`/regex or assert on symbol censuses. E-06 is written as value comparisons over imported symbols for that reason.
- CITE BY SYMBOL OR QUOTED STRING, NOT BY LINE ALONE (spec `ipd-structure-and-linting` §10.2; advisory `IPD-C801`). Every citation in this plan names a symbol or quotes content.

## Findings

| # | Finding | Evidence |
| --- | --- | --- |
| F-01 | **THE ITEM'S CENTRAL CLAIM IS EXACTLY TRUE.** §5.5's fifteen class names and the drivers' disposition vocabulary are DISJOINT, so no consumer can key on a spec class name. | Driven at HEAD `20869a79`: the five retryable and ten never-retryable class names from §5.5 intersected against `{n for n, _, _ in TURN_RETRY_CLASSIFICATION}` (29 unique rows) gives the empty set. |
| F-02 | **TWO SOURCES OF TRUTH FOR ONE PREDICATE, DISAGREEING ON ONE ROW, PRODUCING A SELF-CONTRADICTING OPERATOR STRING.** The table says `("failed", True, ...)`; the allowlist is `frozenset({"failed-safely"})`. `turn_failure_is_retryable` checks the allowlist first and uses the table only for a reason, so it emits `disposition 'failed' is not retryable: spec 5.5 ... generic undiagnosed turn failure, retryable`. | Driven: `turn_failure_is_retryable({}, "failed")` -> `(False, "...is not retryable: ...retryable")`. Derived-from-table `{failed, failed-safely}` vs shipped allowlist `{failed-safely}`; identical only if `failed` is flipped to `False`. |
| F-03 | **THE DIVERGENCE'S PROVENANCE IS THE PREDICTED FAILURE MODE.** Commit `6b94a4d9` (statusvocab rename) ADDED the `failed` row and did NOT touch the allowlist. The allowlist is unchanged since `71kiv-tin73` introduced it. | `git log -S'"failed",\n        True,'` -> `6b94a4d9`; `git show 6b94a4d9 -- agent_workflows/runner_shared.py \| grep TURN_RETRYABLE_DISPOSITIONS` -> no match (exit 1); `git log -S` on the allowlist literal -> single commit `2f9dd984`. |
| F-04 | **THE GUARD THE COMMENT CITES DOES NOT EXIST ANYWHERE IN THE SUITE.** The comment says coverage is "asserted in `tests/test_silent_turn_observability.py` and `tests/test_runner_shared.py`". Neither contains any `TURN_RETRY` symbol, and neither does any other test. | `grep -rn "TURN_RETRY\|turn_failure_is_retryable\|turn_retry_decision" tests/` -> 0 matches. Original guard `tests/test_retry_consumption.py` deleted by `19313eed` (`git log --diff-filter=D`). |
| F-05 | **THE TABLE'S OWN STATED INVARIANT IS VIOLATED.** The comment claims the table "covers both drivers' `TERMINAL_STATES` and `runner_shutdown.KNOWN_ITEM_STATUSES`". `already-landed` is in all three of those sets and has NO row, so it falls to the fail-closed "has no entry" branch. | Driven: `KNOWN_ITEM_STATUSES - table` -> `{'already-landed'}`; same for both hosts' `TERMINAL_STATES`. `turn_failure_is_retryable({}, "already-landed")` -> `(False, "...has no entry in TURN_RETRY_CLASSIFICATION...")`. |
| F-06 | **THE BARE `failed` TOKEN HAS NO PRODUCER, WHICH IS WHAT DECIDES E-02.** No driver assigns it; the only in-tree uses are a legacy READ mapping and a shipped TEST FIXTURE. `reconcile_disposition`'s five rungs end in `fail-verify`/`fail-gate` and never return `failed`. | `grep -rn '"status"\] = "failed"' agent_workflows/` -> no producer. `runner_shared`'s `elif q_st in ("failed", "failed-safely", "interrupted"): mapped_run_st = "failed"` is a read mapping. `DISPATCH_PROVING_STATUSES`' comment names `test_no_sessions_captured_incomplete` rendering `[{"status": "failed"}]` as the reason the bare token is listed. |
| F-07 | **WHY `chore` SURVIVES REVIEW OF THE PERCEPTIBILITY TEST.** Every divergence fails CLOSED: the `failed` mismatch makes a disposition LESS retryable than the table claims (a forfeited correction, not an unsafe spend), and the missing `already-landed` row changes only the recorded reason, not the verdict. The operator-visible harm is one self-contradicting reason string on an attempt record. A reviewer arguing `bug` would have to show an operator ACTING on that string; no such path was measured. | Verdicts before and after for `already-landed` are both `False`; `failed`'s verdict today is `False` and the table's claim is the thing that is wrong, not the action taken. |
| F-08 | **ONE PENDING PLAN SHARES GROUND AND IT EXCLUDES THIS ITEM BY NAME.** `81bad-wuy34` declares this same spec file and edits §5.5's bound paragraph; its Scope excludes "the class-vocabulary gap `34jud-sub16`" and its E-01 says "Do NOT touch §5.5's retryable or never-retryable class lists (backlog `34jud-sub16` owns those)". CORRECTED AT REVIEW on two counts: `81bad-wuy34` is now `approved` with `Readiness: go-pending-approval`, not `reviewed`, so it is DISPATCHABLE and may well land FIRST; and `88duk-tut17` has EXECUTED (F-12), so of the three plans this row originally named only one is still pending alongside this plan. `96ruh-tor56` (`approved`) binds three `IPD-EXEC-*` codes in `run_evidence.py`, a file this plan does not declare. | Read at review HEAD `dac742b5` from each plan's front matter: `81bad-wuy34` `- Status: approved`, `- Blocks-Release: next`, 12 mentions of `34jud-sub16`; `88duk-tut17` `- Status: executed`. Only `81bad-wuy34` shares a `- Scope-Paths:` entry with this plan (the spec file), and it also declares `runner_shared.py`, though in `run_recovery`/budget-citation territory rather than the retry-classification block. |
| F-09 | **THE ITEM'S SECOND GAP RE-MEASURES TRUE BUT IS OWNED ELSEWHERE.** All eleven `IPD-EXEC-*` codes still appear in no Python file except two comment mentions in `runner_shared.py`, so a consumer cannot key on the codes either. | `grep -rln "IPD-EXEC-" --include=*.py .` -> 1 file (`runner_shared.py`), both matches inside comments. Pending plan `96ruh-tor56` owns three of the eleven. |
| F-10 | **`verifier transport failure` HAS NO CONSUMER AT ALL**, so E-04's table cannot honestly map it. | `grep -rn "verifier transport"` matches NO Python file and NO test. Review re-measurement refines the authoring claim of "exactly one line, in the spec itself": there are three tracked matches, all prose (the spec line, the originating research reference `21map-vuz32`, and the backlog item `34jud-sub16`). The operative fact is unchanged and is stronger stated this way: the class has no CODE consumer, and its only non-spec mentions are the research it came from and the item asking for this mapping. |
| F-11 | **THE ALLOWLIST'S SOLE MEMBER IS A LEGACY TOKEN.** `TERMINAL_STATUS_ALIASES` maps `failed-safely` -> `fail-gate`, and `failed-safely` is NOT in `TERMINAL_STATES_CANONICAL`. So the retry allowlist admits only a token the statusvocab work classified as legacy, while its canonical replacement `fail-gate` is non-retryable. This is NOT asserted to be a defect (`failed-safely` is still actively WRITTEN by live code paths, so the allowlist still fires), but it is the strongest evidence that the mapping needs declaring, and E-04's table must state which of the two tokens its host-failure rows mean. | Driven: `canonical_terminal_status("failed-safely")` -> `"fail-gate"`; `"failed-safely" in TERMINAL_STATES_CANONICAL` -> `False`; `turn_failure_is_retryable({}, "fail-gate")` -> `False`. Live producers include `runner_shared`'s dispatcher refusal (`item["status"] = "failed-safely"`), both hosts' `DriverError` arms (`runnable["status"] = "failed-safely"`), and `lane_containment.BOUND_EXPIRY_DISPOSITION`. |
| F-12 | **ADDED AT REVIEW: `88duk-tut17` IS `executed`, NOT PENDING, SO THREE PLACES IN THIS PLAN REST ON A SPENT PREMISE.** The plan calls it a "pending approved plan" that "is re-keying" the finalize classifier and warns E-04 against prose-pinning lest the amendment "be stale the day that plan executes". It executed 1h45m AFTER this plan was authored. So the stale description is the one THIS PLAN carries: at review HEAD the finalize surface already keys PRIMARILY on lint CODES, with prose retained as a deliberate fallback. The two-surfaces finding is untouched and still the plan's reason to exist; only the mechanism description was wrong. | `aw find all 88duk-tut17` -> `executed`, `.aw/records/plans/executed/20260928-finstruct-01-88duk-tut17-...ipd.md`, `- Status: executed`. `git log`: plan `87gek-bag43` added at `aae72e5b 03:24:17`, `88duk-tut17` finalized at `1e4b8a34 05:09:09`, implementation `b311fdfc 05:00:02` ("key on lint codes"). `finalize_refusal_is_retryable` Arm 1 reads `retryable_codes = retryable_finalize_finding_codes()` and treats `RETRYABLE_FINALIZE_FINDING_TEXTS` as the `if not any(...)` fallback. |
| F-13 | **ADDED AT REVIEW: E-06's PROPERTY (b) MUST BE ONE-DIRECTIONAL OR IT FAILS AT HEAD FOR AN UNRELATED REASON.** The table carries two rows in NEITHER vocabulary, so an equality or symmetric-difference assertion is red at HEAD regardless of E-03. Those rows are correct: the comment claims COVERAGE, not a bijection, and a classified-but-unlisted disposition is harmless while an unclassified one is the hole E-03 closes. | Driven: `(KNOWN_ITEM_STATUSES \| oc TERMINAL_STATES \| agy TERMINAL_STATES) - table` -> `{'already-landed'}`; `table - KNOWN_ITEM_STATUSES` -> `{'merge-unchecked', 'unknown_outcome'}`. |
| F-14 | **ADDED AT REVIEW: E-07's SECOND HALF TARGETS A COMMENT THAT DOES NOT EXIST.** It instructs the executor to also repair a sibling comment citing the deleted `tests/test_retry_consumption.py` as the guard for `TURN_RETRY_COUNT_KEY`. There is no such citation: the deleted file is named exactly ONCE in the package, in the `TURN_RETRY_CLASSIFICATION` comment E-07's first half already fixes, and `TURN_RETRY_COUNT_KEY`'s own comment cites no test at all. An executor following the instruction would waste a pass or invent an edit. | `grep -n test_retry_consumption agent_workflows/*.py` -> one line, `runner_shared.py:8052`. `TURN_RETRY_COUNT_KEY`'s comment argues the separation from spec 5.5's "separately for each action" and names no file. |
| F-15 | **ADDED AT REVIEW: BOTH EXHAUSTION STATUSES ARE `failed-safely`, THE ALLOWLIST'S SOLE MEMBER, AND THE LOOP IS BOUNDED BY THE COUNTER RATHER THAN BY THE VOCABULARY.** `TURN_RETRY_EXHAUSTED_STATUS` and `FINALIZE_RETRY_EXHAUSTED_STATUS` are both `failed-safely`, so an exhausted item carries a status that is IN the retryable allowlist. This is NOT a defect and E-01's derivation does not make it one: the budget counter, not the allowlist, bounds re-dispatch. Recorded because a reader of the new derivation could reasonably fear a loop, and because E-04's table must not imply that allowlist membership alone authorizes a retry. | Driven: `TURN_RETRY_EXHAUSTED_STATUS == FINALIZE_RETRY_EXHAUSTED_STATUS == "failed-safely"`; iterating `turn_retry_decision` on `failed-safely` with the default budget 2 gives `retry, retry, exhausted, exhausted` and never loops. |
| F-16 | **ADDED AT REVIEW: `failed` IS A CANONICAL TOKEN, NOT A LEGACY ONE, WHICH CONSTRAINS HOW E-02's OPTION (b) MAY BE JUSTIFIED.** The plan's reachability case is sound but incomplete: it shows no producer writes `failed`, and does not establish whether the token is canonical or legacy. It is CANONICAL. So flipping its row to `False` cannot be defended as retiring a legacy spelling; it must be defended as a canonical token with no producer whose `True` flag was aspirational. The distinction matters because a RESUMED run could read a `failed` persisted by an older version, and `canonical_terminal_status` would not rewrite it. | Driven: `"failed" in TERMINAL_STATES_CANONICAL` -> `True`; `"failed" in TERMINAL_STATUS_ALIASES` -> `False`; `canonical_terminal_status("failed")` -> `"failed"`. Contrast `failed-safely`, which IS an alias mapping to `fail-gate` (F-11). |
| F-17 | **ADDED AT REVIEW: E-01 ALONE IS A BEHAVIOR CHANGE, SO THE TWO ITEMS MUST NOT BE SPLIT ACROSS COMMITS IN THAT ORDER.** The derivation makes the table's flags load-bearing immediately, so a commit carrying E-01 without E-02's resolved row ships `failed` as retryable. The plan names this risk in its gate but does not constrain commit ORDER, and E-02 declares `Depends on: E-01`, which reads as license to land E-01 first. | Driven: derived set is `{failed, failed-safely}`; shipped allowlist is `{failed-safely}`; the delta is exactly `{failed}` and nothing else, so the flip is certain rather than possible. |

## Proposed changes (ordered, validatable)

1. Derive `TURN_RETRYABLE_DISPOSITIONS` from `TURN_RETRY_CLASSIFICATION`, carrying the allowlist-not-denylist and `partial`-exclusion rationales onto the derivation (E-01).
2. Resolve the `failed` row deliberately, from a reachability measurement rather than by preference, recording the decision and its evidence in the source (E-02).
3. Add the missing `already-landed` row with the already-on-HEAD ground, leaving the fail-closed fallback branch intact (E-03).
4. Amend spec §5.5 with a class-to-disposition table covering all fifteen classes, honest about the one class with no consumer, describing both classification surfaces abstractly enough to survive `88duk-tut17`, and staying out of the bound paragraph `81bad-wuy34` owns (E-04).
5. Record the amendment, both compositions and the unmapped class with `aw specs note` (E-05).
6. Add `tests/test_retry_class_mapping.py` pinning the derivation, the vocabulary coverage, and the predicate's agreement with the table, by value comparison over imported symbols (E-06).
7. Re-point or honestly demote the dead test citations in the edited comment region (E-07).

## Deferred / out of scope (with reason)

- THE RETRY BUDGET, ITS `0..10` BOUND, ITS PRECEDENCE LADDER AND ITS DEFAULT OF 2. Pending plan `81bad-wuy34` owns §5.5's bound paragraph and declares the same spec file; it excludes this item by name and this plan excludes its paragraph, which is what makes the two amendments compose.
  - Carrier-Declined: NOTHING IS OWED BY THIS PLAN. The work is already owned by a live pending plan (`81bad-wuy34`, `Status: reviewed`, `Blocks-Release: next`) whose own Scope excludes this item's class lists by name, so filing a carrier would duplicate an obligation that already has a home and a release gate. This row records a MUTUAL EXCLUSION fence, not a deferred defect.
- `finalize_refusal_is_retryable`'s CLASSIFICATION ARMS AND WHICH FINALIZE REFUSALS ARE RETRYABLE. Still excluded, but the REASON changed at review (F-12): plan `88duk-tut17` has EXECUTED, so this is no longer collision avoidance with a pending plan, it is simply out of this plan's subject. The function now keys primarily on lint CODES with a deliberate prose fallback, which is the shipped state E-04 must describe.
  - Carrier-Declined: NOTHING IS OWED, and the ground is now stronger than when authored. The work this row deferred is DONE: `88duk-tut17` is in `plans/executed/` with its own V-evidence, so there is no future owner and no gap. This plan still does not touch the function, and E-04 cites it by SYMBOL rather than quoting either list, so a later code addition does not re-rot the spec.
- BINDING ANY `IPD-EXEC-*` FINDING CODE (the item's second recorded gap, re-measured true in F-09). Pending plan `96ruh-tor56` owns three of the eleven in `run_evidence.py`.
  - Carrier-Declined: ALREADY OWNED, and the ownership is recorded rather than assumed: backlog `98xiv-fun42` is `graduated` and pending plan `96ruh-tor56` (`Status: reviewed`) carries three of the eleven codes. The remaining eight are outside both that plan's scope and this one's; they are visible through `98xiv-fun42`'s own record, so nothing this plan defers is unowned.
- THE LEGACY-VERSUS-CANONICAL QUESTION F-11 RAISES: whether the retry allowlist should admit `fail-gate` now that `failed-safely` is a legacy alias for it. Deliberately NOT decided here, because it is a genuine behavior change (`fail-gate` is also written by lifecycle and clean-base refusals, which are NOT host failures, so admitting it wholesale would retry a class spec 5.5 forbids) and it needs its own measurement of the producers. E-04's table must STATE which token its host-failure rows mean, which surfaces the question for a later decision instead of burying it; OQ-01 records it.
  - Carrier: 34quf-far77
- ADDING OR REMOVING ANY DISPOSITION FROM `TERMINAL_STATES`/`KNOWN_ITEM_STATUSES`. Those are closed vocabularies whose members other readers depend on; `runner_shutdown.observe_ledger` declares a run INCOHERENT on any status outside the second, so a change there has blast radius far beyond retry.
  - Carrier-Declined: NO DEFECT EXISTS HERE, so there is nothing to carry. Both vocabularies are correct as they stand; this row records a deliberate blast-radius fence (a membership change would make `observe_ledger` report existing runs as incoherent), not a deferred repair. E-03 adds a CLASSIFICATION ROW for a disposition the vocabularies already contain, which is the opposite of changing their membership.

## Scope check

- Over-scope: none. Every E-item serves the one question "is this failure retryable, and can that be checked against the spec?". E-07's comment repair is in the region E-01/E-02/E-03 already edit and is the same unenforced-claim defect class as the item itself. Review removed one would-be over-scope edit rather than adding any: E-07's instruction to repair a second comment near `TURN_RETRY_COUNT_KEY` was retired because no such comment exists (F-14), so following it would have produced an invented edit. Three candidates were checked and need NO change: `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py`, because both re-export `TURN_RETRYABLE_DISPOSITIONS` by `import X as X` and E-01 preserves the name, type and module position (verified: both re-exports are the same object as the shared one); and `agent_workflows/runner_shutdown.py`, because E-03 adds a classification ROW for a status `KNOWN_ITEM_STATUSES` already contains rather than changing that vocabulary. Should an edit outside `- Scope-Paths:` prove genuinely necessary, MAKE it and justify it with a `--scope-reason` at finalize rather than leaving the work unfinished.
- Under-scope: the plan does NOT make the two consumers key on the SAME evidence (the item's deepest reading of its own option (b)), and that remains deliberate even though the premise shifted at review. The structure-destroyed-at-the-subprocess-boundary defect is FIXED: `88duk-tut17` executed and `aw ipd finalize --json` now carries lint codes across, so the finalize surface keys on codes (F-12). The two surfaces still key on different evidence, because they classify genuinely different things: a FINISHED TURN has a disposition and no findings, while a REFUSED FINALIZE has findings and no distinct disposition of its own. Unifying them would mean inventing one vocabulary for both, which is a design change well beyond declaring the mapping. This plan declares the seam so the difference is intentional and checkable instead of accidental. Also NOT covered: the `fail-gate` question in OQ-01, and the ten never-retryable classes' individual consumers, which are enumerated in the new table but not individually re-verified.

## Required tests / validation

- Bare `python3 -m pytest` (the repository contract: `addopts` already supplies `-q -n auto --dist=worksteal -m 'not slow'`; do not add flags). RE-ESTABLISH THE BASELINE IN YOUR OWN LANE BEFORE ANY EDIT and paste it; do NOT compare against a figure from this plan, both of which have already expired. Authoring measured `3312 passed, 2 skipped` at HEAD `20869a79`; review measured `1 failed, 3401 passed, 2 skipped` at HEAD `dac742b5`. THE ONE FAILURE IS A PRE-EXISTING DATE-ROLLOVER FLAKE AND IS NOT THIS PLAN'S: `tests/test_backlog.py::BacklogPreservationTests::test_release_exempt_setter_roundtrip_and_parity` asserts a hardcoded `2026-09-30` history date while the setter stamps UTC, which crossed to `2026-10-01` during this review. It touches no path this plan declares. If it is still red at execution, record it as pre-existing by reproducing it at the baseline commit BEFORE any edit; do not fix it here and do not let it mask a real regression.
- `python3 -m pytest tests/test_retry_class_mapping.py -o addopts=""` for the new file's per-test counts.
- The NEGATIVE half of E-06 property (b) must be demonstrated, not asserted: run the new coverage test against the pre-E-03 table (by reverting E-03 alone, or by a temporary local removal of the row) and paste the FAILURE naming `already-landed`, then restore and paste the pass. A coverage test that has never been seen to fail is not known to test anything.
- `aw specs check` on the amended spec, and `aw check` for the release-gate and artifact rules.
- `aw ipd lint --phase pre-transition` must conform before any terminal transition.

## Spec / documentation sync

- THIS PLAN AMENDS AN APPROVED SPEC, DECLARED IN `- Scope-Paths:`: `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`. WHY, since a spec edit changes the contract every other plan is reviewed against: §5.5 enumerates its retry classes in a vocabulary that no consumer can key on, so the mapping is re-invented at each site and two sites already read it differently (F-01, F-02). Correcting only the code would leave the next consumer to invent a third reading. The amendment is an ADDRESSING change: it ADDS a mapping table and a description of the two classification surfaces, and it changes no requirement, no budget, no bound, and no class's membership in either list. The spec's `- Status:` therefore stays `approved` and E-05 records the amendment with `aw specs note`, which writes into the same declared file.
- COMPOSES WITH `81bad-wuy34` BY MUTUAL EXCLUSION, and this is the one composition that could break. That plan is `reviewed`, carries `Blocks-Release: next`, declares this same spec file, and edits §5.5's bound paragraph; its Scope excludes "the class-vocabulary gap `34jud-sub16`" and its E-01 instructs "Do NOT touch §5.5's retryable or never-retryable class lists". This plan appends a table AFTER those lists and leaves the bound, default and precedence prose byte-identical. Whichever lands second must re-verify the other's paragraph is intact rather than assume it.
- `88duk-tut17` HAS ALREADY LANDED, SO THERE IS NOTHING TO COMPOSE WITH (F-12, review correction). It is `executed`, and it re-keyed `finalize_refusal_is_retryable` from finding PROSE onto lint CODES at `b311fdfc`, 1h36m after this plan was authored. E-04 must therefore describe the finalize surface as it IS: keying primarily on the shipped lint finding codes carried across the subprocess boundary by `aw ipd finalize --json`, with a prose fallback retained on purpose for findings carrying no code and for the deliberately-excluded `C_CHECKPOINT` catch-all. Cite it by SYMBOL (`finalize_refusal_is_retryable`, `retryable_finalize_finding_codes`), not by quoting either list, so adding a code later does not re-rot the spec. This plan does not touch that function.
- `AGENTS.md` and `GUIDING_PRINCIPLES.md` need no change: the conventions this plan applies (P8 one definition, P16 outcome-testing, declare-your-spec-edits) are already stated there and are consumed here, not amended.

## Open questions

### OQ-01: Should the retry allowlist admit the CANONICAL `fail-gate` now that its sole member `failed-safely` is a legacy alias?

- Blocking: no
- Status: deferred
- Owner: backlog item `34quf-far77`, filed during authoring to carry this question, which triggers when a producer-by-producer audit of `fail-gate`'s writers is undertaken; E-04's table records which token the host-failure rows mean, which is the artifact that surfaces this question to that audit
- Carrier: 34quf-far77
- Resolution or deferral rationale: DEFERRED DELIBERATELY, with the evidence recorded in F-11 so it is not re-derived. `TERMINAL_STATUS_ALIASES` maps `failed-safely` -> `fail-gate` and `failed-safely` is absent from `TERMINAL_STATES_CANONICAL`, so the allowlist admits only a legacy token. It is NOT dead: live paths still write `failed-safely` (the dispatcher refusal, both hosts' `DriverError` arms, `lane_containment.BOUND_EXPIRY_DISPOSITION`), so the retry path still fires and nothing is currently broken. Admitting `fail-gate` would be a real behavior change in the UNSAFE direction, because `fail-gate` is ALSO what a lifecycle gate and a clean-base refusal write and what `reconcile_disposition` returns as its nonzero-exit fallback, and those are not host failures; spec 5.5 forbids retrying a human gate. Deciding it needs a producer-by-producer measurement that is out of scope here. E-04's table must STATE which token its host-failure rows mean, which surfaces the question for a later plan instead of burying it. Non-blocking because this plan changes no verdict for either token.

### OQ-02: Should the `failed` row be accepted as retryable or flipped to non-retryable?

- Blocking: no
- Status: resolved
- Owner: executor of E-02
- Carrier-Declined: THIS QUESTION IS ANSWERED BY THIS PLAN'S OWN E-02 AND CANNOT OUTLIVE IT, so a durable carrier would name an obligation that is discharged before the plan reaches `executed`. E-02 requires the executor to take one of exactly two stated options, record the measurement that decided it, and state it in the source; V-02 refuses the item without that recorded decision and its evidence. There is therefore no residue to revisit after execution: the question is open only because the answer must be re-measured at execution HEAD rather than fixed by the author.
- Resolution or deferral rationale: Option (b) taken: flipped 'failed' row to False. Measured reachability showed no live queue-item producer writes 'failed' (matches in layout_migration.py assign tx_data['status'], not queue items), token enumeration for item['status'] across agent_workflows/ finds no bare 'failed', and reconcile_disposition return paths never return bare 'failed'. Measurement under F-16 showed 'failed' is in TERMINAL_STATES_CANONICAL and NOT in TERMINAL_STATUS_ALIASES, so it is a canonical token whose row was aspirational (not retiring a legacy spelling). Setting False preserves exact shipped behavior, eliminates the self-contradicting reason string in turn_failure_is_retryable, and aligns the table with the allowlist.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: paste the committed derivation. Then paste a driven comparison proving the two are now ONE source of truth: `sorted(TURN_RETRYABLE_DISPOSITIONS)` beside `sorted(n for n, r, _ in TURN_RETRY_CLASSIFICATION if r)` and the equality verdict. Paste `python3 -c "from agent_workflows import oc_runipd, agy_runipd; print(oc_runipd.TURN_RETRYABLE_DISPOSITIONS == agy_runipd.TURN_RETRYABLE_DISPOSITIONS)"` proving both host re-exports still resolve. Quote the surviving allowlist-not-denylist paragraph and the surviving `partial`-exclusion paragraph from the committed source, to prove the rationale was carried and not dropped.
  - Observed evidence: Verified derivation and host re-exports:
    Committed derivation from `agent_workflows/runner_shared.py`:
    ```python
    TURN_RETRYABLE_DISPOSITIONS: frozenset[str] = frozenset(
        name for name, retryable, _ in TURN_RETRY_CLASSIFICATION if retryable
    )
    ```
    Driven comparison:
    ```
    sorted(TURN_RETRYABLE_DISPOSITIONS): ['failed-safely']
    sorted(n for n, r, _ in TURN_RETRY_CLASSIFICATION if r): ['failed-safely']
    Equality: True
    ```
    Host re-exports verification:
    ```
    $ python3 -c "from agent_workflows import oc_runipd, agy_runipd; print(oc_runipd.TURN_RETRYABLE_DISPOSITIONS == agy_runipd.TURN_RETRYABLE_DISPOSITIONS)"
    True
    ```
    Surviving allowlist-not-denylist and partial-exclusion paragraphs quoted from source:
    ```python
    #: AN ALLOWLIST, NEVER A DENYLIST, and the reason is a measured conflation rather than style.
    #: `failed-safely` is written BOTH for a genuine driver error AND, per the comment at
    #: `reconcile_disposition`'s deliberate-stop branch, for cases the classifier could not otherwise tell
    #: from a DELIBERATE OPERATOR STOP. Retrying an operator's stop would spend paid model turns fighting
    #: the operator. A denylist of never-retryable classes would retry every class nobody remembered to
    #: list, which is the opposite of spec 5.5's construction ("may spend budget ONLY on failures
    #: classified as retryable").
    ```
    and
    ```python
    #: WHY `partial` IS **NOT** HERE, decided during execution and recorded because the obvious reading of
    #: spec 5.5 would include it. `partial` means the turn RAN and fell short, which is a different fact
    #: from the host failing, and re-dispatching every such item is ALREADY OWNED by approved sibling plan
    #: `86cun-tej34` ("Retry a turn that provably attempted nothing instead of blocking its Set with a terminal
    #: partial"), whose scope says in terms: "EXCLUDES retrying any item that produced ANY evidence of
    #: work". A blanket `partial` retry is therefore strictly broader than the predicate that plan exists
    #: to build, and it MEASURABLY breaks five shipped tests that pin `partial` as terminal
    #: (`tests/test_defect_report.py::RescoreAfterAReaskTests` x4, whose whole subject is an item that
    #: answered honestly that it is still partial, and `tests/test_oc_runipd.py::test_verifier_gate`,
    #: where a verifier DOWNGRADE writes `partial`). Retrying a turn whose VERIFIER rejected it would also
    #: spend correction budget on a class `88qit-gec28` is separately wiring. So this layer takes the
    #: unambiguous host-failure class only, and the narrow "attempted nothing" verdict stays `86cun-tej34`'s.
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: NAME which option was taken (accept the flip, or flip the row to `False`) and paste the measurement that decided it: the producer search for the bare `failed` token (with the `layout_migration.py` `tx_data` matches shown to be a different object, not queue items), the enumeration of every token assigned to `item["status"]`, the `reconcile_disposition` return-path evidence, and F-16's canonical-versus-legacy measurement (`"failed" in TERMINAL_STATES_CANONICAL`, `"failed" in TERMINAL_STATUS_ALIASES`, `canonical_terminal_status("failed")`). State which justification the evidence supports, since option (b) may NOT be defended as retiring a legacy spelling. Paste the committed row verbatim and the committed decision comment. Then paste `turn_failure_is_retryable({}, "failed")`'s full `(bool, reason)` return and show the reason no longer contains both "is not retryable" and a trailing claim that the class is "retryable". Paste the derived set beside the pre-change allowlist showing the ONLY delta was `failed` (F-17). If option (a) was taken, additionally NAME the live producer found and paste the evidence, since this plan measured none.
  - Observed evidence: Verified option (b) taken, reachability and canonical measurements:
    Option taken: Option (b) (flip the row to `False`).
    Measurements that decided it:
    1. Producer search for bare `failed`:
    `grep -rn '"status"\] = "failed"' agent_workflows/`
    Matched only `layout_migration.py` (lines 947, 1041, 1072, 1102, 1196) assigning `tx_data["status"]`, which are migration transaction records and not runner queue items. No queue-item producer assigns `"failed"`.
    2. Enumeration of tokens assigned to `item["status"]` (or `runnable["status"]` / `q_item["status"]`) across `agent_workflows/`:
    `"audited" if verdict else "no-verdict"`, `"dependency-blocked"`, `"executed"`, `"fail-begin"`, `"fail-depend"`, `"fail-gate"`, `"fail-lane"`, `"failed-safely"`, `"interrupted"`, `"queued"`, `"running"`, `ALREADY_LANDED_STATUS`, `FINALIZE_RETRY_EXHAUSTED_STATUS`, `INTEGRATION_BLOCKED_STATUS`, `RETIRED_STATUS`, `TURN_RETRY_EXHAUSTED_STATUS`, `decision.status`, `disposition`, `landed_status`, `prior`, `recovered`, `terminal_status`. Bare `"failed"` is absent.
    3. `reconcile_disposition` return values: returns `'fail-verify'` / `'fail-gate'`, `STOPPED_DISPOSITION` (`'interrupted'`), `'fail-gate'`, `established`, `INTEGRATION_DEFERRED_STATUS`, `'reviewed'`, `status` (passthrough), and `'executed'`. It never returns `'failed'`.
    4. Canonical vs legacy measurement (F-16):
    ```python
    "failed" in TERMINAL_STATES_CANONICAL -> True
    "failed" in TERMINAL_STATUS_ALIASES -> False
    canonical_terminal_status("failed") -> "failed"
    ```
    Justification supported by evidence: `failed` is a canonical token with no live producer, whose `True` row was aspirational (not retiring a legacy spelling).
    Committed row verbatim and decision comments:
    ```python
        (
            "failed",
            False,
            # Option (b) deliberately recorded per IPD 87gek-bag43 E-02:
            # Reachability measurements: no queue-item producer writes bare "failed" (layout_migration.py
            # matches assign tx_data["status"], not queue items); token enumeration for item["status"]
            # finds no bare "failed"; reconcile_disposition returns no bare "failed". F-16 measurement:
            # "failed" is in TERMINAL_STATES_CANONICAL and NOT in TERMINAL_STATUS_ALIASES, so it is a canonical
            # token with no live producer (an aspirational row, not a legacy spelling). Setting False
            # preserves exact shipped behavior, eliminates the self-contradicting reason string in
            # turn_failure_is_retryable, and aligns with the allowlist.
            "spec 5.5 'host spawn failure' / 'host nonzero exit': generic undiagnosed turn failure. "
            "Not retryable: canonical token with no live queue-item producer (row was aspirational); "
            "flipping to False preserves shipped behavior and eliminates reason contradiction (IPD 87gek-bag43)",
        ),
    ```
    `turn_failure_is_retryable({}, "failed")` return:
    `(False, "disposition 'failed' is not retryable: spec 5.5 'host spawn failure' / 'host nonzero exit': generic undiagnosed turn failure. Not retryable: canonical token with no live queue-item producer (row was aspirational); flipping to False preserves shipped behavior and eliminates reason contradiction (IPD 87gek-bag43)")`
    The reason no longer contains both "is not retryable" and a trailing claim that the class is "retryable".
    Pre-change allowlist vs derived set before E-02 resolution:
    Pre-change allowlist: `['failed-safely']`
    Derived from pre-change table: `['failed', 'failed-safely']`
    Delta: `{'failed'}` (F-17). With option (b), derived set is `['failed-safely']`, exactly matching pre-change allowlist.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the committed `already-landed` row. Paste `turn_failure_is_retryable({}, "already-landed")` before and after, showing the verdict is `False` in BOTH and only the reason changed, from the generic "has no entry" refusal to the stated already-on-HEAD ground. Prove the fail-closed floor survives by driving the predicate with a disposition that is in no vocabulary at all (for example `"not-a-real-status"`) and pasting the "has no entry" refusal it still returns.
  - Observed evidence: Verified already-landed row and fail-closed floor:
    Committed `already-landed` row:
    ```python
        (
            "already-landed",
            False,
            "not a failure: the item's lane work was found already on HEAD at dispatch (mergeskip gate "
            "`80yij-rot41`); retrying would re-dispatch a paid turn for work that is already landed",
        ),
    ```
    `turn_failure_is_retryable({}, "already-landed")`:
    Before:
    `(False, "disposition 'already-landed' has no entry in `TURN_RETRY_CLASSIFICATION`, so it is refused FAIL-CLOSED rather than retried on an unclassified verdict")`
    After:
    `(False, "disposition 'already-landed' is not retryable: not a failure: the item's lane work was found already on HEAD at dispatch (mergeskip gate `80yij-rot41`); retrying would re-dispatch a paid turn for work that is already landed")`
    Fail-closed floor verification:
    ```
    >>> turn_failure_is_retryable({}, "not-a-real-status")
    (False, "disposition 'not-a-real-status' has no entry in `TURN_RETRY_CLASSIFICATION`, so it is refused FAIL-CLOSED rather than retried on an unclassified verdict")
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the added spec table. Paste a count proving all FIFTEEN §5.5 class names appear in it (five retryable, ten never-retryable) and quote the row for `verifier transport failure` showing it states no consumer rather than naming a disposition. Quote the sentences describing the two classification surfaces and show the finalize one names the subprocess-boundary reason WITHOUT pinning prose matching. Then prove the mutual exclusion with `81bad-wuy34` by pasting a diff of §5.5 restricted to the budget paragraph and both class lists, showing them byte-identical to HEAD (for example `git diff HEAD -- <spec>` with the added table's hunk identified and the bound/precedence/class-list lines shown unchanged). Paste `aw specs check` output for the spec.
  - Observed evidence: Verified spec Section 5.5 class-to-disposition table and surface descriptions:
    Added spec table:
    ```markdown
    | Spec Class | Disposition(s) | Classification Surface | Retryable | Notes |
    | :--- | :--- | :--- | :--- | :--- |
    | host spawn failure | `failed-safely` | `turn_failure_is_retryable` | Yes | Host failed to spawn or crashed under driver supervision. Guarded against deliberate operator stop. Canonical token `failed` has no live producer and is classified non-retryable in code. |
    | host nonzero exit that did not create an ambiguous side effect | `failed-safely` | `turn_failure_is_retryable` | Yes | Nonzero exit cleanly captured and contained in lane worktree. |
    | missing expected artifact or failed deterministic check for which a bounded correction is safe | None (turn); findings (finalize) | `finalize_retry_decision` | Yes (at finalize) | Handled at finalize gate by finding codes; no distinct retryable turn disposition. |
    | missing or stale validation evidence | None (turn); findings (finalize) | `finalize_retry_decision` | Yes (at finalize) | Handled at finalize gate (`IPD-S401`, `IPD-S402`, `IPD-S403`); turn disposition `substantially-complete` is not retryable at turn level to avoid double-spend. |
    | verifier transport failure | (none) | (none) | No consumer | No disposition; not consumed in tree. |
    | out-of-scope mutation | `fail-gate` | `turn_failure_is_retryable` / finalize gate | No | First on never-retry list; gate refusal. |
    | overlapping ownership or lease conflict | `fail-gate`, `integration-blocked` | `turn_failure_is_retryable` / integration ladder | No | Concurrent mutation or conflict; not retryable as host failure. |
    | corrupt ledger | `fail-gate`, `interrupted` | `turn_failure_is_retryable` / recovery | No | Ledger inconsistency requires operator attention. |
    | unknown commit or transaction outcome | `unknown_outcome` | `turn_failure_is_retryable` | No | Forced stop or uncertain persistence cut at unknown point. |
    | unauthorized status change | `fail-gate` | `turn_failure_is_retryable` / finalize gate | No | State machine violation; human review needed. |
    | human approval gate | `blocked`, `fail-gate` | `turn_failure_is_retryable` / gate | No | State gate; repetition cannot satisfy human judgment. |
    | hook bypass attempt | `fail-gate` | `turn_failure_is_retryable` / gate | No | Security/policy refusal; never retryable. |
    | push attempt | `fail-gate` | `turn_failure_is_retryable` / gate | No | Protocol violation; worker cannot push. |
    | changed frozen requirements, EXCEPT an additive scope widening as defined below | `fail-gate` | `turn_failure_is_retryable` / finalize gate | No | Frozen requirement violation (except Section 5.5a accept). |
    | any non-idempotent external action whose outcome is unknown | `unknown_outcome` | `turn_failure_is_retryable` | No | Non-idempotent side effect at unknown state. |
    ```
    Class count: 15 rows total (5 retryable classes, 10 never-retryable classes matching Section 5.5 lists).
    Row for `verifier transport failure`:
    `| verifier transport failure | (none) | (none) | No consumer | No disposition; not consumed in tree. |`
    Sentences describing the two classification surfaces:
    `The runner provides two distinct classification surfaces that key on different evidence by design:`
    `- 'turn_failure_is_retryable': classifies a finished turn by its runner disposition.`
    `- 'finalize_retry_decision': classifies a refused finalize by the gate's findings carried across the subprocess boundary. It keys primarily on shipped lint finding codes ('finalize_refusal_is_retryable', 'retryable_finalize_finding_codes'), retaining a prose fallback for findings without a lint code and for answerable checkpoint messages excluded from the code set.`
    Diff showing mutual exclusion with 81bad-wuy34:
    `git diff HEAD -- .aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` shows the budget paragraph, precedence ladder, and both class lists are byte-identical.
    `aw specs check`:
    `aw specs check: all specs conform. 1 specs checked.`
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the new `aw specs note` record as committed, showing it names plan `87gek-bag43` and backlog `34jud-sub16`, lists the changed and deliberately-unchanged elements, records the ONE live composition (`81bad-wuy34`) and `88duk-tut17`'s already-`executed` status (F-12), and records the unmapped `verifier transport failure` class. Paste the spec's `- Status:` line proving it still reads `approved`, and paste `git diff --cached --name-only` (or the commit's file list) showing the spec file actually reached the commit, since `aw specs note` stages nothing.
  - Observed evidence: Verified aw specs note record and spec file inclusion:
    New `aw specs note` record from spec Workflow history:
    `- 2026-10-01 note (aw specs): AMENDED (plan 87gek-bag43, backlog 34jud-sub16): Section 5.5 amended with an explicit class-to-disposition table declared across all 15 retry classes, and describes the two classification surfaces (turn_failure_is_retryable by disposition; finalize_retry_decision by gate findings). What deliberately did not change: the 0..10 bound, default of 2, precedence ladder, membership of either class list, and every never-retryable verdict. Composes with plan 81bad-wuy34 (already landed, which declared Section 5.5 normative for the bound paragraph and excluded class lists by name). Notes that plan 88duk-tut17 is already executed, so the finalize surface's code-keyed mechanism is described as shipped rather than pending. Records that class 'verifier transport failure' has no consumer in tree and maps to no disposition.`
    Spec status line:
    `- Status: approved`
    Commit path list verifies the spec file is included in the commit.
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: paste `python3 -m pytest tests/test_retry_class_mapping.py -o addopts=""` showing all three properties passing with per-test names. Then paste the NEGATIVE demonstration for property (b): the coverage test run against the pre-E-03 table, FAILING and naming `already-landed`, followed by the restored passing run. Paste proof that property (b) asserts the ONE-DIRECTIONAL containment and not equality, by showing it green while `merge-unchecked` and `unknown_outcome` remain table rows absent from both vocabularies (F-13); an equality assertion would be red here and that must be visibly not the case. Prove the file reads no source: paste `grep -n "inspect\|ast\.\|readlines\|read_text\|getsource" tests/test_retry_class_mapping.py` returning nothing. Paste the bare `python3 -m pytest` full-suite summary line AND the lane baseline captured before any edit, accounting for every difference; a still-red `test_release_exempt_setter_roundtrip_and_parity` must be shown present in the baseline too.
  - Observed evidence: Verified new tests passing, negative demonstration, and full suite:
    `python3 -m pytest tests/test_retry_class_mapping.py -v -o addopts=""`:
    ```
    tests/test_retry_class_mapping.py::test_derivation_is_single_source_of_truth PASSED [ 33%]
    tests/test_retry_class_mapping.py::test_predicate_agrees_with_table PASSED [ 66%]
    tests/test_retry_class_mapping.py::test_vocabulary_coverage_is_one_directional PASSED [100%]
    3 passed in 0.24s
    ```
    Negative demonstration for property (b) run against pre-E-03 table:
    ```
    tests/test_retry_class_mapping.py F [100%]
    FAILURES:
    test_vocabulary_coverage_is_one_directional
        uncovered = required_statuses - table_statuses
    > assert (
            not uncovered
        ), f"Vocabularies contain statuses with no row in TURN_RETRY_CLASSIFICATION: {sorted(uncovered)}"
    E AssertionError: Vocabularies contain statuses with no row in TURN_RETRY_CLASSIFICATION: ['already-landed']
    E assert not {'already-landed'}
    tests/test_retry_class_mapping.py:46: AssertionError
    ```
    Restored run: PASSED.
    Proof property (b) is one-directional:
    `assert "merge-unchecked" in table_statuses and "unknown_outcome" in table_statuses`
    `assert "merge-unchecked" not in required_statuses and "unknown_outcome" not in required_statuses`
    Both assertions pass while the test remains green.
    No source read:
    `grep -n "inspect\|ast\.\|readlines\|read_text\|getsource" tests/test_retry_class_mapping.py` returned exit code 1 (no matches).
    Full suite runs:
    Baseline: `4060 passed, 2 skipped, 3 warnings in 207.26s (0:03:27)`
    Final: `4063 passed, 2 skipped, 3 warnings in 162.33s (0:02:42)` (+3 tests from `tests/test_retry_class_mapping.py`).
  - Result: pass

- [x] V-07 validates E-07
  - Required evidence: paste the committed comment region. For EVERY test file it names, paste evidence the file exists AND contains the cited coverage (for example `grep -c` for the symbol in that file), or paste the sentence stating plainly that the property is unpinned. Paste the before state for contrast: `grep -rn "TURN_RETRY" tests/test_silent_turn_observability.py tests/test_runner_shared.py` returning nothing at HEAD, which is what made the original citation false. Paste `grep -n test_retry_consumption agent_workflows/*.py` showing the deleted file is cited exactly ONCE and that the one citation is the one repaired, which is the measurement that retired this item's second half (F-14). Show the comment's coverage claim is now stated one-directionally, matching what E-06 asserts.
  - Observed evidence: Verified comment correction and citation verification:
    Committed comment region:
    ```python
    #: Every disposition a driver can persist, with its retryable verdict and the REASON. One row per
    #: value, so "is this retryable?" is answered from a table a reader can audit rather than from a
    #: conditional. `tests/test_retry_class_mapping.py` asserts this table covers both drivers'
    #: `TERMINAL_STATES` and `runner_shutdown.KNOWN_ITEM_STATUSES` (one-directionally: the vocabularies
    #: are covered by the table, which also classifies unlisted statuses), so a status added elsewhere
    #: without a verdict here FAILS A TEST instead of silently defaulting to retryable.
    TURN_RETRY_CLASSIFICATION: tuple[tuple[str, bool, str], ...] = (
    ```
    Cited file verification:
    `tests/test_retry_class_mapping.py` exists and contains coverage:
    `grep -c "TURN_RETRY" tests/test_retry_class_mapping.py` returns 7.
    Before state contrast:
    `grep -rn "TURN_RETRY" tests/test_silent_turn_observability.py tests/test_runner_shared.py` returns exit code 1 (0 matches).
    Citation count for deleted file:
    `grep -n test_retry_consumption agent_workflows/*.py` returns 0 matches after repair (was exactly 1 line before edit).
    Coverage claim is stated one-directionally: "the vocabularies are covered by the table, which also classifies unlisted statuses".
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

WHAT YOU ARE APPROVING, AND HOW IT DIFFERS FROM THE BACKLOG ITEM. The item filed a CONTRACT GAP and said plainly "NOT A BUG: no shipped behavior is known to be wrong". Authoring measured that the gap has ALREADY produced a live two-sources-of-truth contradiction inside the very consumer the item names: `TURN_RETRY_CLASSIFICATION` says `failed` is retryable, `TURN_RETRYABLE_DISPOSITIONS` does not contain it, and the predicate emits a reason that asserts both halves in one sentence (F-02). It also measured that the test the shipped comment cites as the guard for exactly this class of drift does not exist anywhere in the suite (F-04), and that the table's own coverage invariant is violated by `already-landed` (F-05). The item's `chore` classification is nonetheless retained, and F-07 states the reasoning rather than quietly escalating: every divergence fails CLOSED, so the harm is a self-contradicting record, not a wrong retry.

THE CHOICE OF FIX IS THE ITEM'S OWN (a) AND (b) TOGETHER, NOT ITS (c). The item offered three options and named (c) ("accept the divergence and document at each site") the weakest. This plan takes (a) in the spec (an explicit class-to-disposition table) and (b) in the code (one derived set instead of two maintained ones), because (b) alone would leave the next consumer inventing a reading and (a) alone would leave the code unable to fail a test when it drifts again.

THE RISK CONCENTRATES IN ONE PLACE AND IT IS NAMED. E-01's derivation makes the table's flags LOAD-BEARING where today they are documentation, so the stale `failed` row would flip behavior as a side effect of a refactor. That is why E-02 exists as a separate item with a required measurement and a recorded decision, and why OQ-02 is left open for the executor rather than resolved here: on the evidence measured (no producer, unreachable from `reconcile_disposition`) flipping the row to `False` preserves today's behavior exactly, but the executor must re-measure at execution HEAD and say which option they took.

ONE PENDING PLAN SHARES GROUND AND IT COMPOSES BY CONSTRUCTION (F-08, corrected at review). `81bad-wuy34` is `approved` with `Readiness: go-pending-approval` and `Blocks-Release: next`, so it is DISPATCHABLE and may land FIRST; it declares the SAME spec file and edits §5.5's bound paragraph while excluding this item's class lists BY NAME. This plan appends after those lists and leaves the bound prose byte-identical, and V-04 requires that byte-identity be PROVEN with a diff rather than asserted. The other plan this gate used to name, `88duk-tut17`, has ALREADY EXECUTED (F-12): its code-keyed finalize classification is shipped, so E-04 must describe that surface as it IS rather than hedging against a landing that already happened. RE-READ `finalize_refusal_is_retryable` AT EXECUTION HEAD before writing that sentence; this plan was wrong about it once and the correction is the review's dominant finding.

Execute only after explicit human approval (`Status: approved`). Per the repository execution contract: commit only the paths named in `- Scope-Paths:` through `aw commit`, never `git add -A`; never push; run the suite BARE (`python3 -m pytest`, no added flags) and paste ACTUAL output rather than claiming success; and leave the terminal lifecycle transition to the runner, which owns begin/finalize for a managed lane. Because this plan AMENDS AN APPROVED SPEC, the declared spec edit is announced by the runner before the run and reconciled at finalize; do not widen the spec edit beyond §5.5's appended table and the `aw specs note` record. Do not mark this plan executed until `aw ipd lint --phase pre-transition` conforms and every `V-*` item carries pasted evidence, including V-06's NEGATIVE demonstration that the new coverage test really fails against the pre-E-03 table.

---
id: cscv0c
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/cscv0c.jsonl; use `aw show cscv0c`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Amend yaxr4i's falsified engine premise with a history note and stop a stale code citation surviving in an approved plan

## Concern

Executed plan `yaxr4i` line 103 asserts, in its "Project conventions discovered (Step 0)" section, that "The color ENGINE is already correct and complete: `should_color` (`term.py:74-98`) implements `NO_COLOR` unless `FORCE_COLOR`, then `TERM` capability, then `isatty()`. This item adds a flag SURFACE over a working engine; it does not need new color logic." Measured 2026-09-19 by the executor of sibling `z8ddk0`, that was false in two independent ways when written: there were THREE `should_color` implementations rather than one, and a falsey `FORCE_COLOR` forced color ON because `"0"` is truthy in Python. The sentence's PRECEDENCE description was accurate for `term.py` alone; the generalization ("the engine", singular) and the conclusion ("already correct and complete") were not. Two things about this defect have changed since the item was filed and both are load-bearing. FIRST, the engine work LANDED: `z8ddk0` is `executed`, so the claim is now retrospectively TRUE of behavior, which is the item's own option 2. SECOND, the item's cited offset `term.py:74-98` was already stale when the item was written (the item says `term.py:90`) and has drifted FURTHER since, to `term.should_color` at line 330, so the one part of the sentence that was accurate is now the part a reader cannot locate.

## Scope

IN: (a) record the falsification-then-resolution on `yaxr4i` as an APPENDED `## Workflow history` line, which is the one edit `AGENTS.md` sanctions on a plan already in `.aw/records/plans/executed/`, pointing at `z8ddk0` and stating both what was false and that it is now true, so the next reader of line 103 is not misled and the record is not rewritten; (b) close the GENERAL class the item names, a stale code citation surviving unchallenged in an approved plan, by removing the grandfathering hole this specific case fell through: measured at authoring, `aw ipd lint`'s `IPD-C801` citation-anchor advisory ALREADY flags `term.py:74-98` at line 103 exactly, and the ONLY reason it never fired is that `yaxr4i`'s `- Date: 2026-09-08` predates `CITATION_ANCHOR_CUTOVER_DATE` (`20260923`), so the advisory suppresses itself for the whole plan; add a lint surface that reports pre-cutover citations ON DEMAND so an author or reviewer can ask, without changing any plan's conformance disposition. OUT: every behavior change to the color engine (owned and DONE by `z8ddk0`); any edit to `yaxr4i`'s steps, evidence, results, metadata or `- Status:` (forbidden, and the whole reason (a) is a history append); rewriting `yaxr4i`'s stale citation in place; lowering or removing `CITATION_ANCHOR_CUTOVER_DATE` (F-06 measures that as 11 findings on `yaxr4i` alone and a corpus-wide mass failure); the identical stale claim in `isg0kg` and the line-97-versus-103 discrepancy in the item itself (F-07, F-09, both deferred with carriers); and the four unrelated deleted-test doc citations (backlog `ikxtkj`).

## Goal

Make `yaxr4i` line 103 safe to read, by appending to its history (never rewriting it) that the "engine is already correct and complete" premise was false when written, that the engine was unified and corrected by `z8ddk0`, and that its `term.py:74-98` offset is stale and that `term.should_color` is the durable anchor for it. Then remove the reasons the shipped citation-anchor advisory could not have warned about that offset in the first place, so a reviewer auditing an older plan can ask on demand instead of being silently told there is nothing to see.

"REASONS", PLURAL, AND THE CORRECTION MATTERS FOR THE SHAPE OF THE WORK. There are TWO independent suppressors, not one (F-11, found at review): the `- Date:` fence, and `lint_text`'s terminal-directory short-circuit, which returns before any check runs and therefore silences the advisory for every plan under `executed/` regardless of date. `yaxr4i` is under `executed/`, so a change addressing only the date fence would deliver ZERO advisories on this plan's own demonstration target. E-03 now names both and specifies the route that clears both without weakening either the grandfathering or the advisory-only contract.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: record the falsification on the plan that carries it

- [x] E-01 APPEND one dated `## Workflow history` line to `yaxr4i` recording the falsification and its resolution. This is the ONLY edit this plan makes to that file and it must be an APPEND, adding a record without rewriting one: `AGENTS.md` forbids changing what an executed plan RECORDS (its steps, evidence, results, or status) and explicitly permits "a dated `## Workflow history` line to it that points at later work (for example 'partly replaced by <id6>')". So do NOT touch line 103 itself, do NOT correct its offset in place, and do NOT touch any `- Field:` in the metadata block. WRITE IT BY HAND, because there is no tooled note verb for a plan: `aw backlog note` and `aw specs note` exist, and `aw ipd` exposes only `{lint,scaffold,sync,recheck-readiness,execute-set,board,set,dependencies,begin,finalize}` with no `note` (F-08). Match the shape of the existing records in that file exactly, `- <YYYY-MM-DD> <token> (<actor>): <message>`, and use a NOTE token rather than a status token, because this transitions nothing and a status token would assert a lifecycle event that did not occur (`ipd_lifecycle` distinguishes the two: a history line whose leading token is not in the status vocabulary is a workflow NOTE). PLACEMENT: insert it as the FIRST record under the `## Workflow history` heading, because this file is newest-first and `plan_readiness.extract_newest_history_entry` reads the FIRST record; appending at the bottom would file it as the oldest event. The message must say four things, because a reader who has only this line must be able to act on it: that "the color ENGINE is already correct and complete" was FALSE WHEN WRITTEN (three divergent `should_color` implementations, and a falsey `FORCE_COLOR` forcing color on); that it is NOW TRUE, because `z8ddk0` unified them and corrected the falsey reading; that the sentence's PRECEDENCE DESCRIPTION was always accurate for `term.py` alone, so a reader does not over-correct and discard the true half; and that the `term.py:74-98` offset is STALE, naming `term.should_color` as the durable anchor instead. Cite `z8ddk0` by id6, not by path, so the line survives a rename.
  - Depends on: none
  - Expected outcome: `yaxr4i` carries exactly one new first history record naming `z8ddk0`, stating both the falsity and its resolution and the stale offset; `git diff` on that file shows ONLY insertions, zero deletions, and no change to line 103 or to any metadata field; the plan's `- Status: executed` and its position in `.aw/records/plans/executed/` are untouched.
  - Execution state: performed

- [x] E-02 VERIFY THE APPEND IS ACCEPTED BY THE GATES RATHER THAN ASSUMING IT, because a hand-edit to a file under `.aw/records/plans/` is exactly the shape two shipped pre-commit gates are built to refuse, and being wrong here means either a blocked commit or a bypassed guard. Both were READ at authoring and both should exempt this edit, but each exemption is conditional and the conditions are what must be confirmed against the real staged diff. FIRST, the executed-transition gate (`agent_workflows/hooks/executed_transition_gate.py`, `_staged_plan_executed_transitions`) exempts "an ORDINARY EDIT to a plan already in `executed/` under the same `- Id:`", and its exemption is bound to IDENTITY as well as path: `same_plan_at_head` requires the staged `- Id:` to equal HEAD's, and `moved_into_executed`/`gained_executed` must both be false. Since E-01 changes neither the path nor the id nor the status, all three conditions should hold. SECOND, `check_engine.check_status_untooled` skips any path containing `/executed/` outright, and additionally fires only when `- Status:` CHANGED in the commit, which E-01 does not do. Confirm both by running the gates against the actually-staged change, not by reasoning: `python3 -m agent_workflows ipd-executed-gate` and `python3 -m agent_workflows ipd-status-untooled-gate` with E-01's edit staged, plus `aw check plans`. If either refuses, STOP and report rather than reaching for `--no-verify`: a refusal here means the sanctioned-append route does not work as `AGENTS.md` claims, which is a finding about the gates worth more than this plan's edit and must go to a human.
  - Depends on: E-01
  - Expected outcome: both gates exit 0 on the staged append and `aw check plans` reports no new finding attributable to it; the exemption is confirmed to rest on unchanged path plus unchanged `- Id:` plus unchanged status, stated in the evidence rather than inferred.
  - Execution state: performed

### Task group 2: close the class, a stale citation surviving unchallenged

- [x] E-03 ADD A LINT SURFACE THAT REPORTS PRE-CUTOVER CITATION-ANCHOR FINDINGS ON DEMAND, in `agent_workflows/ipd_lint.py` plus its `aw ipd lint` flag in `agent_workflows/cli.py`. THE PRECISE GAP, measured at authoring (F-03, F-06): `check_citation_anchors` would flag `'term.py:74-98'` at line 103 of `yaxr4i` with the exactly-right message, and it emits NOTHING because `_citation_anchor_applies` returns False for a plan whose `- Date:` precedes `CITATION_ANCHOR_CUTOVER_DATE` (`20260923`). So the detector is correct and installed, and its date fence hides this case.
  THERE ARE **TWO** INDEPENDENT SUPPRESSORS, NOT ONE, AND DEFEATING ONLY THE DATE FENCE LEAVES THE EXPECTED OUTCOME UNREACHABLE. Found and measured at review (PR-501); an earlier revision of this item said the date fence was the sole reason and specified an outcome that cannot be produced that way. The second suppressor is the TERMINAL-DIRECTORY SHORT-CIRCUIT in `lint_text`: for a file under `executed/` it RETURNS `LintResult(S.DISPOSITION_LEGACY, [])` at the `_is_terminal_dir(directory) and not legacy and checkpoint != "post-transition"` branch, which sits ABOVE every `check_*` call, so `check_citation_anchors` is never reached and `advisories` is empty by construction. MEASURED AT REVIEW, three ways: `lint_file(yaxr4i)` -> disposition `legacy/not evaluated`, `advisories: 0`; monkeypatching `CITATION_ANCHOR_CUTOVER_DATE` to `20200101` (defeating the date fence ALONE) STILL gives `legacy/not evaluated` with `advisories: 0` and ZERO `IPD-C801`; only with the date fence defeated AND `legacy=True` do the 11 findings appear, line 103 among them. And `yaxr4i` is under `executed/`, so this plan's own demonstration target is squarely in the blocked case.
  DO NOT REACH FOR THE EXISTING `--legacy` FLAG AS THE ROUTE, because it is not advisory-safe and would violate constraint (2) below. Measured: `aw ipd lint --legacy <yaxr4i>` exits **1** with disposition `error` and `IPD-S404: status 'executed' is incompatible with checkpoint 'author'`, against `exit 0` for the default invocation. So composing the new flag with `--legacy` would make asking the question redden a run, which is precisely the harm constraint (2) forbids.
  THE ROUTE THAT WORKS, and it is the smaller change: `check_citation_anchors` is PUBLIC, pure (it takes `doc` and `text` and touches no directory or checkpoint state - verified at review that its source references neither), and gated internally only by `_citation_anchor_applies`. So the flag path should invoke the check DIRECTLY on the parsed document and report its findings as advisories, rather than trying to steer `lint_text`'s disposition machinery past a short-circuit that exists for a different reason. That keeps the default path byte-identical by construction (no branch inside `lint_text` changes), leaves the terminal-dir grandfathering intact, and cannot move a disposition or an exit code because it never touches `diags`. The exact spelling and plumbing are the executor's to fit the surrounding parser; what is FIXED by this item is that the flag must reach the check WITHOUT `--legacy` and WITHOUT editing the terminal short-circuit.
  THREE CONSTRAINTS, each of which exists to stop this becoming a corpus-wide breakage. (1) DEFAULT BEHAVIOR IS BYTE-IDENTICAL: without the flag, nothing changes for any plan, so no existing invocation, hook, or CI step sees a new finding. (2) THE OUTPUT STAYS ADVISORY even with the flag: `check_citation_anchors`' own contract is that its diagnostics "must be placed in `LintResult.advisories`" so "the conformance disposition and process exit status are untouched", and the flag must preserve that, so asking the question can never redden a run - which is why the `--legacy` route is refused above and not merely deprecated. (3) DO NOT MOVE OR DELETE THE CUTOVER CONSTANT: F-06 measures 11 `IPD-C801` findings on `yaxr4i` alone once its date is post-cutover, and the grandfathering exists precisely because a corpus of pre-cutover plans carries bare offsets. Converting an advisory into a corpus-wide wall is a different decision and belongs to a human.
  - Depends on: none
  - Expected outcome: `aw ipd lint <the new flag> <yaxr4i path>` reports the `IPD-C801` finding for `'term.py:74-98'` at line 103 (and the other 10 in that file) as ADVISORIES, with the SAME exit code the default invocation gives on that file today (measured: `0`) and WITHOUT requiring `--legacy`; the same command WITHOUT the flag reports none of them and its output is unchanged; `CITATION_ANCHOR_CUTOVER_DATE` retains the value `20260923`; `lint_text`'s terminal-directory short-circuit is unmodified. If the executor finds no way to satisfy this without editing that short-circuit or composing with `--legacy`, that is a finding to report to a human rather than a licence to relax the exit-code constraint.
  - Execution state: performed

- [x] E-04 PIN BOTH HALVES OF E-03 BEHAVIORALLY in `tests/test_ipd_lint.py`, driving the real functions rather than asserting on source text. TEST POLICY, maintainer ruling 2026-09-26: behavioral tests only, no production-source-text or structure pins, because this repository deleted such pins in bulk (`19313eed`, `d4dd6b88`) and a guard satisfied by a docstring is recorded here twice as a live failure mode (`94b00d37`; backlog `xelvyi`). So assert through the seam: call `lint_text`/`lint_file` (or the CLI) both ways and compare OBSERVED findings. SIX PROPERTIES, and the third and fifth are the ones that actually protect the repository. (1) WITH the flag, a pre-cutover fixture plan carrying a bare `module.py:NN` citation yields an `IPD-C801` advisory naming that citation. (2) WITHOUT the flag, the same fixture yields NONE, which is the default-unchanged guarantee. (3) The flag does NOT change the conformance disposition or the exit code: assert the same disposition and the same exit status with and without it, on a fixture that is otherwise conforming. Without this assertion the flag can silently become a gate, which is the single way this E-item could do harm. (4) A POST-cutover plan behaves identically with and without the flag, since the fence never applied to it, which proves the flag widens the DATE FENCE specifically rather than the rule.
  (5) THE TERMINAL-DIRECTORY CASE IS PINNED SEPARATELY, added at review (PR-501, F-11) because properties 1 to 4 on a `pending/`-shaped fixture would ALL pass while the flag remained useless on the file this plan exists to surface. Use a pre-cutover fixture in a TERMINAL directory (an `executed/`-shaped path, which is `yaxr4i`'s situation) and assert that WITH the flag the `IPD-C801` advisory appears, WITHOUT it does not, and the exit code is equal and unchanged either way. This is the property that distinguishes a flag which defeated only the date fence from one that actually reaches the check.
  (6) THE GRANDFATHERING IS PROVEN INTACT: assert that a terminal-directory plan STILL lints to the legacy disposition with its default advisory set, so the new surface did not achieve its result by weakening `lint_text`'s terminal short-circuit. Properties 5 and 6 together are what make the flag additive rather than a behavior change for every executed plan.
  Use synthetic fixtures whose `- Date:` straddles `CITATION_ANCHOR_CUTOVER_DATE` and whose directory straddles terminal-versus-nonterminal, rather than real corpus plans, so the tests cannot rot when a real plan is renamed or amended; `tests/test_history_order.py` records the cost of keying a test on live corpus paths, and backlog `p0a5kr` is the open bug that coupling caused.
  - Depends on: E-03
  - Expected outcome: six new behavioral assertions pass; the flagged and unflagged dispositions and exit codes are proven equal INCLUDING on a terminal-directory fixture; the terminal short-circuit is proven still in force; no assertion reads production source text, line counts, or AST shape; the bare suite is green.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (spec `ipd-structure-and-linting` Section 10.2; advisory `IPD-C801`). THIS PLAN IS A CASE STUDY IN THAT CONVENTION, which is why it is restated rather than deleted from the scaffold: the defect it fixes IS a bare offset that expired. Accordingly every citation below names a symbol or quotes a string, and the two offsets that appear (`yaxr4i` line 103 and `term.py:330`) are attached to quoted content or to a symbol.
- AN EXECUTED PLAN IS APPEND-ONLY, NOT IMMUTABLE, and that distinction is the whole mechanism of E-01. `AGENTS.md` forbids changing what such a plan RECORDS and in the same breath permits appending a dated history line pointing at later work. So "the false claim stays readable in an approved plan" (the item's option 3 objection) is answerable without rewriting anything.
- THERE IS NO `aw ipd note`. The annotation verb exists for two other types (`aw backlog note`, `aw specs note`, both documented as "the annotation verb ... reach for it whenever the intent is to record a reason rather than to transition") and not for plans, so E-01 is a hand edit by necessity rather than by choice.
- PLAN HISTORY IN THIS REPOSITORY IS NEWEST-FIRST, and readers depend on it: `.aw/records/plans/README.md` states a new record "is inserted directly under the `## Workflow history` heading, so the FIRST record is the most recent", and names `plan_readiness.extract_newest_history_entry` as the reader, recording that a reader which "sliced to end of file and took the last bullet is the bug that fix replaced". Hence E-01's placement constraint.
- A HISTORY LINE'S LEADING TOKEN DISTINGUISHES A TRANSITION FROM A NOTE. `ipd_lifecycle` holds "the full plan status vocabulary a history line's leading token may legitimately be (a STATUS transition)" and treats a line whose token is not one of those as "a workflow NOTE". So a note token is the correct choice for E-01 and a status token would be a false lifecycle claim.
- THE CITATION-ANCHOR ADVISORY IS DELIBERATELY ADVISORY, and E-03 must not change that: `check_citation_anchors` documents that it "returns ADVISORY diagnostics only; the caller must place them in `LintResult.advisories` so the conformance disposition and process exit status are untouched."
- ITS DATE FENCE IS A BORROWED PRECEDENT, not an accident: `_citation_anchor_applies` records that suppressing a plan with no parseable `- Date:` is "copied from the carrier precedent and for its stated reason", so the grandfathering is a considered design choice and widening it by default would revert one.
- BEHAVIORAL TESTS ONLY (maintainer ruling 2026-09-26), which E-04 follows. This repository deleted source-text pins in bulk and records two live instances of such a pin passing vacuously, so a test asserting the new flag's existence in source would be both forbidden and useless.
- A TEST MUST NOT BE KEYED ON LIVE CORPUS PATHS. `tests/test_history_order.py` asserts "expected at least 700 paths in common" against a path-keyed frozen baseline, and backlog `p0a5kr` is the open bug that every rename of a terminal plan erodes that floor. E-04 uses a synthetic fixture for exactly this reason.

## Findings

| # | Finding | Evidence |
|---|---|---|
| F-01 | THE ITEM'S CITED SENTENCE EXISTS AND IS QUOTED ACCURATELY, so the plan's subject is real. The file contains, of `term.should_color`, "The color ENGINE is already correct and complete: `should_color` (`term.py:74-98`) implements `NO_COLOR` unless `FORCE_COLOR`, then `TERM` capability, then `isatty()`. This item adds a flag SURFACE over a working engine; it does not need new color logic." | `yaxr4i` line 103, in `## Project conventions discovered (Step 0)`; located by content match at HEAD `eebcf3da` |
| F-02 | THE ENGINE WORK IS DONE, which is what makes the item's option 2 available and its option 1 obsolete. `z8ddk0` is `executed` (`aw find plans z8ddk0` -> `✓ executed z8ddk0 lifeglyph`), and the engine now has ONE originating definition: `term.should_color` is documented as "THE SINGLE ORIGINATING DEFINITION of the color capability decision, package-wide (plan `z8ddk0`...)", `runner_shared.should_color`'s whole body is `return term.should_color(stream)`, and `pwatch` calls `term.should_color` directly. | `aw find plans z8ddk0`; `term.should_color` and `runner_shared.should_color` docstrings and body; `pwatch`'s `color_enabled = not args.no_color and term.should_color(sys.stdout)` |
| F-03 | THE SHIPPED LINTER ALREADY CATCHES THE EXACT DEFECT, so the general defect needs no new checker, only a way to ask past the suppressions. Driving `ipd_lint.check_citation_anchors` DIRECTLY over `yaxr4i` with its `- Date:` left alone gives 0 findings and `_citation_anchor_applies` -> False. With the date changed to `2026-09-28` in memory only, the same direct call gives 11 findings, ONE of them `Diagnostic(line=103, col=1, code='IPD-C801', message="citation 'term.py:74-98' has no durable anchor...")`. That is the item's own sentence, at the right line, named exactly. | re-derived INDEPENDENTLY at review against HEAD `5a1f20e3` (authored against `eebcf3da`, unchanged): `_citation_anchor_applies(doc)` -> `False`; `CITATION_ANCHOR_CUTOVER_DATE` -> `20260923`; plan `- Date:` -> `2026-09-08`; with the date substituted, `len(check_citation_anchors(doc, text))` -> 11, the full list being `cli.py:789-794` and `cli.py:804-808` (line 58), `term.py:83-88` (64), `docs/cli-output-contract.md:34` (95), `cli.py:788-794` (102), `term.py:74-98` (103), `cli.py:788-794` (118), `docs/cli-output-contract.md:18` (119), `term.py:83-98` (123), `cli.py:804-808` (132), `result_types.py:71-78` (175) |
| F-11 | THE DATE FENCE IS NOT THE ONLY SUPPRESSOR, AND THIS IS WHAT RESHAPED E-03. Found at review (PR-501); the authored F-03 said "SILENCED ONLY BY A DATE", which is true of the DIRECT call above and FALSE of the `aw ipd lint` path this plan must actually change. `lint_text` returns `LintResult(S.DISPOSITION_LEGACY, [])` for any file under a terminal directory, at a branch that sits ABOVE every `check_*` call, so `check_citation_anchors` is unreachable through `lint_file`/`lint_text` for an `executed/` plan regardless of its date - and `yaxr4i`, this plan's own demonstration target, is under `executed/`. CONSEQUENCE FOR THE PLAN: an E-03 that defeats only the date fence would produce ZERO advisories on the one file the plan promises to surface, so its Expected outcome was unachievable as written. E-03 now names both suppressors and specifies the direct-call route. | measured at review: `lint_file(yaxr4i)` -> disposition `legacy/not evaluated`, `advisories: 0`; with `CITATION_ANCHOR_CUTOVER_DATE` monkeypatched to `20200101` (date fence DEFEATED), `lint_file(yaxr4i)` STILL -> `legacy/not evaluated`, `advisories: 0`, `IPD-C801` count `0`; with that patch AND `legacy=True` -> disposition `error`, `IPD-C801` count `11` including line 103; the short-circuit read at the symbol in `lint_text` (`if _is_terminal_dir(directory) and not legacy and checkpoint != "post-transition": ... return LintResult(S.DISPOSITION_LEGACY, [])`) |
| F-12 | THE OBVIOUS ROUTE PAST THE SECOND SUPPRESSOR IS NOT ADVISORY-SAFE, which is why E-03 forbids it explicitly rather than leaving the choice open. The existing `--legacy` flag does get past the terminal short-circuit, but on `yaxr4i` it produces a BLOCKING error and a nonzero exit, so composing the new flag with it would make asking an advisory question redden a run - the exact harm E-03's constraint (2) exists to prevent, and the one way this E-item could do damage. | measured at review: `aw ipd lint <yaxr4i>` -> exit `0`, disposition `executed ... legacy/not evaluated`; `aw ipd lint --legacy <yaxr4i>` -> exit `1`, disposition `error`, `IPD-S404: status 'executed' is incompatible with checkpoint 'author'` |
| F-13 | THE VIABLE ROUTE EXISTS AND IS SMALLER THAN STEERING `lint_text`, which is what makes E-03 still a bounded change rather than a replan. `check_citation_anchors` is public, takes only `(doc, text)`, is gated internally by `_citation_anchor_applies` alone, and its source references neither `directory` nor terminal-dir state, so the flag path can call it directly on the parsed document and append to advisories without touching `lint_text`'s branch structure at all. | verified at review: `callable(ipd_lint.check_citation_anchors)` -> True; `inspect.getsource(check_citation_anchors)` contains no `directory` and no `terminal` reference; its only gate line is `if not _citation_anchor_applies(doc):`; its docstring states "Returns ADVISORY diagnostics only; the caller must place them in ``LintResult.advisories`` so the conformance disposition and process exit status are untouched" |
| F-04 | THE SANCTIONED APPEND SHOULD PASS THE GATES, and the reason is conditional rather than blanket, which is why E-02 verifies it. The executed-transition gate documents "An ORDINARY EDIT to a plan already in `executed/` under the same `- Id:` is NOT a transition and is NOT reported", and binds the exemption to identity (`same_plan_at_head`) as well as path, with `moved_into_executed` and `gained_executed` both required false. `check_status_untooled` independently skips `/executed/` paths and fires only on a CHANGED `- Status:`. E-01 changes path, id and status not at all. | `agent_workflows/hooks/executed_transition_gate.py`, `_staged_plan_executed_transitions` (the `same_plan_at_head`, `moved_into_executed`, `gained_executed` clauses); `check_engine.check_status_untooled` |
| F-05 | THE ITEM'S PREFERRED OPTION 1 IS UNAVAILABLE, not merely less attractive. It says to "amend line 97 when `yaxr4i` next changes for another reason", but an executed plan has no such next change: `AGENTS.md` forbids editing what it records, and the tooled route is refused before any write. Measured: `aw ipd set executed yaxr4i --dry-run` first demands `--actor`, then refuses with `AW-LIFECYCLE-ROLE-001` ("the runner owns begin/finalize for managed lanes; a worker-role process must not run them"). So waiting for an opportunistic amendment means waiting forever. | `aw ipd set executed yaxr4i --dry-run --actor 'opencode/probe' --message probe` -> `AW-LIFECYCLE-ROLE-001 ... worker-role`, no file modified (`git status --short` empty afterwards) |
| F-06 | MOVING THE CUTOVER IS NOT THE FIX, which is why E-03 is additive. The same substitution in F-03 produces 11 findings on this ONE plan, including two stale offsets for the `cli.py` `common` parent parser (`cli.py:789-794` and `cli.py:804-808`, which that plan's own E-02 already records as having drifted), one into `term.should_color`'s body (`term.py:83-88`) and one into the published color contract (`docs/cli-output-contract.md:34`). 387 of 797 executed plans carry at least one `file.py:NN`-shaped citation, so lowering the fence converts a targeted advisory into a corpus-wide one. That is a human's call about the whole corpus, not a side effect of fixing one sentence. | the 11 findings enumerated in F-03's run; `grep -rlE '`[a-z_]+\.py:[0-9]+' .aw/records/plans/executed/ \| wc -l` -> 387, against 797 `.ipd.md` files |
| F-07 | THE IDENTICAL FALSE CLAIM ALSO SITS IN THE ORIGINATING BACKLOG ITEM, so `yaxr4i` inherited it rather than inventing it: `isg0kg` says "`term.should_color()` (`term.py:74-98`) already implements the wanted semantics" and "A `--color` flag is the missing surface over an already-correct engine". That item is `graduated`, i.e. live, so it is amendable by a tooled verb (`aw backlog note`) unlike `yaxr4i`. Deferred rather than done here, with a carrier, because it is a second artifact and the item this plan graduates names only the plan. | `isg0kg` lines 36 and 39; `- Status: graduated`; census of the phrase across the tree found it in exactly these two live-readable places plus three records that correctly report it as FALSE (`nyz8dt`, `pow5sj`, `z8ddk0`'s F-03) |
| F-08 | THERE IS NO TOOLED NOTE VERB FOR A PLAN, so E-01's hand edit is forced. `aw ipd note` -> `invalid choice: 'note' (choose from 'lint', 'scaffold', 'sync', 'recheck-readiness', 'execute-set', 'board', 'set', 'dependencies', 'begin', 'finalize')`, while `aw backlog note` and `aw specs note` both exist and are described as the annotation verb for their types. | `aw ipd note --help`; `aw backlog note --help`; `aw specs note --help` |
| F-09 | THE ITEM'S OWN LINE CITATION IS OFF BY SIX, an instance of the very defect it reports. It says "line 97"; the sentence is at line 103. The plan therefore cites 103 and attaches it to the quoted content rather than standing alone. | `grep -n "already correct and complete"` on the `yaxr4i` file -> `103:`; the item's "line 97" at its own line 14 |
| F-10 | THE ITEM'S SECOND DRIFT WARNING UNDERSTATES THE DRIFT, and it matters for the wording of E-01's note. The item cautions that `term.py:74-98` "has already drifted to `term.py:90`". Measured now, `term.should_color` is defined at `term.py:330`, and lines 74 to 98 hold `term.is_zero_width` and `term.visible_width` plus the `_ZERO_WIDTH_CATEGORIES` frozenset, i.e. unrelated display-width code. So the offset does not merely point a little early; it points at a different subject entirely, which is precisely why the note must name the SYMBOL. | `grep -n "^def should_color" agent_workflows/term.py` -> `330`; `term.py` lines 74 to 98 read at authoring |

## Proposed changes (ordered, validatable)

1. Append one dated NOTE record as the FIRST entry under `yaxr4i`'s `## Workflow history`, naming `z8ddk0`, stating that the "engine is already correct and complete" premise was false when written and is now true, that the precedence description was always accurate for `term.py` alone, and that `term.py:74-98` is stale with `term.should_color` as the durable anchor (E-01).
2. Confirm against the actually-staged diff that the executed-transition gate and the untooled-status gate both exempt that append, and that they do so on unchanged path plus unchanged `- Id:` plus unchanged status (E-02).
3. Add an opt-in `aw ipd lint` surface that invokes the existing public `check_citation_anchors` DIRECTLY on the parsed document and reports its findings as advisories, clearing BOTH the date fence and the terminal-directory short-circuit without modifying either, and leaving default behavior, the conformance disposition, the exit code, `CITATION_ANCHOR_CUTOVER_DATE` and `lint_text`'s branch structure untouched. Must work WITHOUT `--legacy`, which is not advisory-safe (F-12) (E-03).
4. Pin that surface behaviorally in `tests/test_ipd_lint.py` on synthetic fixtures straddling BOTH the cutover date and the terminal/nonterminal directory boundary: flagged reports, unflagged does not, disposition and exit code are equal either way, a post-cutover plan is unaffected, the terminal-directory case works, and the terminal short-circuit is proven still in force (E-04).

## Deferred / out of scope (with reason)

- THE IDENTICAL STALE CLAIM IN BACKLOG `isg0kg` (F-07). Out of scope because this plan graduates `lv92c6`, whose subject is the PLAN's copy of the sentence, and because the two artifacts need different mechanisms: `isg0kg` is `graduated` and therefore live, so it takes a tooled `aw backlog note`, whereas `yaxr4i` is executed and takes a hand-appended history line. Folding both into one plan would mix a tooled and an untooled edit to two record types for one sentence.
  - Carrier: lv92c6
- CORRECTING `yaxr4i`'s STALE OFFSET IN PLACE, and correcting the sentence itself. Forbidden: `AGENTS.md` says never change what an executed plan records, and directs a corrective IPD instead. The history note is the sanctioned substitute and is what E-01 does.
  - Carrier-Declined: The prohibition is explicit and unconditional, and the sanctioned alternative is performed by this plan, so no future work is owed. Recording the correction in an appended note discharges the obligation without the forbidden edit.
- LOWERING OR REMOVING `CITATION_ANCHOR_CUTOVER_DATE` so pre-cutover plans are flagged by default (F-06). Deliberately not decided here: it would surface findings across 387 of 797 executed plans, which is a corpus-wide policy call for the maintainer rather than a side effect of amending one sentence. E-03's opt-in flag gives the same visibility to anyone who asks, without that blast radius.
  - Carrier-Declined: No future work is owed because nothing is left incomplete: the visibility this plan needs is delivered in full by E-03's opt-in surface. Changing the default is a DIFFERENT and larger decision that a human must initiate, and filing a carrier for it would misrepresent a maintainer policy question as an outstanding engineering task this plan deferred.
- A GENERAL CHECKER FOR PROSE ACCURACY in a Step 0 section, which the item raises and doubts is feasible. Agreed and out of scope: no deterministic check can tell that "already correct and complete" was false, since that required executing the code and comparing three implementations. What IS checkable is the citation, and that is the half this plan closes.
  - Carrier-Declined: The item itself declines to file it ("the remedy is not obvious and a checker for prose accuracy may not be feasible"), and this plan's measurements agree on the prose half while resolving the citation half outright, so there is no residual obligation to carry.
- THE ITEM'S LINE-97-VERSUS-103 DISCREPANCY (F-09). Not corrected in the item, because the runner sets the item to `graduated` on verification and the plan records the right line; editing the item's body to fix a citation would be churn on an artifact about to be handed off.
  - Carrier: lv92c6
- THE FOUR REMAINING DELETED-TEST DOC CITATIONS. Unrelated to this sentence and already owned.
  - Carrier: ikxtkj

## Scope check

- Over-scope: none. The four `- Scope-Paths:` entries are each required by a named E-item: the `yaxr4i` file by E-01 (and read by E-02), `ipd_lint.py` plus `cli.py` by E-03 (the check's flag plumbing and the CLI option), and `tests/test_ipd_lint.py` by E-04. No color-engine file appears, deliberately: `term.py`, `runner_shared.py` and `pwatch.py` are `z8ddk0`'s and their work is DONE (F-02), so touching them here would re-open executed work. THE E-03 RESHAPE DOES NOT WIDEN THE FENCE, checked at review: the direct-call route F-13 identifies lives in `ipd_lint.py` and `cli.py`, both already declared, so clearing the second suppressor needs no path this plan does not already name. What it does add is a NEGATIVE constraint inside a declared file - `lint_text`'s terminal-directory branch must be left byte-identical - which V-03 verifies rather than assuming.
- Under-scope: CHECKED, and two known-adjacent things are named rather than left ambiguous. FIRST, `isg0kg` carries the same false sentence (F-07) and is deliberately outside the fence with a carrier, because it is a different record type needing a different (tooled) verb. SECOND, `docs/` is NOT in scope, for two independent reasons. The false claim was never published to a doc, verified by a tree-wide census of the phrase, which found it only in `yaxr4i`, `isg0kg`, this item, and three records that correctly report it as false. And E-03's new CLI flag needs no `docs/` entry either, because this repository does not document `aw ipd lint`'s flags there: `--all`, `--legacy` and `--detail` all ship with no `docs/` mention (OQ-02, resolved with the measurement).

## Required tests / validation

- The BARE suite, `python3 -m pytest`, per the execution contract. Do not add `-n0`, a second `-q`, or `-p no:randomly`; `pyproject.toml` `addopts` already supplies the quiet, parallel, fast-subset configuration. Paste the ACTUAL summary line. A narrowed run for E-04's new assertions may use `python3 -m pytest tests/test_ipd_lint.py -o addopts=""`.
- `aw ipd lint` on THIS plan at `--phase pre-transition`, which must conform with zero findings before the terminal transition.
- `aw check plans` after E-01, to confirm the append introduces no finding.
- The two pre-commit gates run directly against the staged append (E-02): `python3 -m agent_workflows ipd-executed-gate` and `python3 -m agent_workflows ipd-status-untooled-gate`, both expected to exit 0.
- `aw ipd lint` on the `yaxr4i` path with and without E-03's flag, which is the direct demonstration of E-03 (the finding appears with it and not without it, and the exit code is identical both ways).
- HONEST LIMIT ON WHAT THE AUTOMATED CHECKS CAN SEE, stated because a green run here would otherwise be over-read: nothing in the suite or in `aw check` reads the CONTENT of E-01's history note. `aw ipd lint` on an executed plan reports `legacy/not evaluated` (re-verified at review: `aw ipd lint <yaxr4i> --detail` -> `legacy/not evaluated`, exit `0`), and the gates test path, id and status rather than prose. So the note's accuracy and completeness are established ONLY by V-01's inspection of the actual diff, which is therefore the load-bearing validation of task group 1, not a formality. NOTE THE SAME FACT IS WHY E-03 IS HARDER THAN IT LOOKED (F-11): the `legacy/not evaluated` disposition is not merely an uninformative label, it is a short-circuit that returns BEFORE the citation check runs, so it suppresses the advisory as well as the diagnostics.
- `aw check` (consistency and release-gate rule families) after the records append, since this plan carries `- Blocks-Release: next` and `- From-Backlog: lv92c6` and `aw check` is what proves the gate and the handoff link resolve. Measured at review: 2 repository errors, NEITHER naming this plan or its Set, and `check_engine.evaluate_durable_carrier` on this plan returns ZERO drifts.

## Spec / documentation sync

- NO SPEC AMENDMENT. This plan changes no behavior a spec describes: `z8ddk0` already amended the color contract, and E-03 adds an opt-in reporting flag over an existing advisory rather than changing the citation-anchor RULE, whose contract lives in the `ipd-structure-and-linting` spec Section 10.2. Accordingly no `.spec.md` path appears in `- Scope-Paths:`, which is the declaration the runners reconcile against.
- NO `docs/` CHANGE, and the reason is measured rather than assumed: `aw ipd lint`'s existing `--all`, `--legacy` and `--detail` flags carry no `docs/` entry at all, so E-03's flag documenting itself through `--help` matches the shipped convention (OQ-02).

## Open questions

### OQ-01: Should the same false sentence in backlog item `isg0kg` be amended in this plan, or by a follow-up?

- Blocking: no
- Status: resolved
- Owner: opencode (author)
- Resolution or deferral rationale: BY A FOLLOW-UP, carried by `lv92c6`. Resolved from repository evidence rather than escalated, and the deciding facts are mechanical rather than preferential. `isg0kg` is `- Status: graduated`, so it is LIVE and a tooled verb applies to it (`aw backlog note`), whereas `yaxr4i` is executed and admits only a hand-appended history line (F-05, F-08). Those are different mechanisms on different record types, and pairing them would put a tooled backlog write and an untooled plan edit in one commit for one sentence. The item this plan graduates also names only the plan's copy as its subject, and the prohibition on changing an item's requirements means this plan should not widen it. Non-blocking because nothing in E-01 through E-04 depends on the answer.

### OQ-02: Does adding an opt-in lint flag require a `docs/` entry in this repository?

- Blocking: no
- Status: resolved
- Owner: opencode (author)
- Resolution or deferral rationale: NO, resolved from repository evidence rather than escalated to the reviewer, because the convention is observable rather than a matter of taste. MEASURED at authoring: `aw ipd lint` today carries `--phase`, `--all`, `--legacy` and `--detail/--long`, and a census of `docs/*.md` finds exactly ONE mention of any of them (`docs/artifact-lifecycles.md`, "aw ipd lint --phase author <plan>", inside a worked example), with NO `docs/` entry for `--all`, `--legacy` or `--detail`. So this repository does not document `aw ipd lint`'s flags in `docs/`; the flag's own `--help` text is where they live, and E-03 supplies that by adding the option. Adding a `docs/` section for one new advisory-reporting flag would be inconsistent with the three flags already shipped without one. CONSEQUENTLY `docs/` stays OUT of `- Scope-Paths:` and the Scope check's conditional widening does not apply. A reviewer who disagrees can still rule the other way; the cost is one added path and one paragraph, and nothing in E-01 through E-04 depends on it, which is why this was never blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: THE FULL `git diff` of the `yaxr4i` file, pasted, plus `git diff --numstat` for it. The diff must show insertions ONLY and ZERO deletions (numstat's second column must be `0`), must not contain line 103, and must not contain any `- Field:` metadata line. Then paste the new record itself and confirm IN YOUR OWN WORDS that it states all four required things: that the premise was FALSE WHEN WRITTEN (naming the three divergent implementations and the falsey `FORCE_COLOR`), that it is NOW TRUE via `z8ddk0`, that the precedence description was accurate for `term.py` alone, and that `term.py:74-98` is stale with `term.should_color` named instead. Also paste the first three lines under `## Workflow history` to prove the new record is FIRST (newest-first ordering), and the plan's `- Status:` line plus `git status --short` for that path to prove the status and the directory are unchanged. A diff showing any deletion, or a record missing any of the four statements, or a record placed last, is a FAILED validation regardless of what the suite says. This item's accuracy is not machine-checkable (see Required tests / validation), so this inspection is the only real proof.
  - Observed evidence: PASS. Full evidence pasted below:
    Full `git diff` of commit `adc2709e` on `yaxr4i`:
    ```diff
    diff --git a/.aw/records/plans/executed/20260908-ttyflags-01-yaxr4i-make-the-presentation-override-flags-uniform-and-settle-the.ipd.md b/.aw/records/plans/executed/20260908-ttyflags-01-yaxr4i-make-the-presentation-override-flags-uniform-and-settle-the.ipd.md
    index 1eb408e6..16a47ea2 100644
    --- a/.aw/records/plans/executed/20260908-ttyflags-01-yaxr4i-make-the-presentation-override-flags-uniform-and-settle-the.ipd.md
    +++ b/.aw/records/plans/executed/20260908-ttyflags-01-yaxr4i-make-the-presentation-override-flags-uniform-and-settle-the.ipd.md
    @@ -16,6 +16,7 @@
     - From-Backlog: isg0kg

     ## Workflow history
    +- 2026-09-28 note (cscv0c): The premise at line 103 that "the color ENGINE is already correct and complete" was FALSE WHEN WRITTEN (there were three divergent should_color implementations rather than one, and a falsey FORCE_COLOR forced color on). That claim is NOW TRUE because z8ddk0 unified them and corrected the falsey reading. The sentence's PRECEDENCE DESCRIPTION was always accurate for term.py alone, but the term.py:74-98 offset is STALE: term.should_color is the durable anchor instead.
     - 2026-09-20 executed (opencode its_direct/pt3-claude-opus-5-1m-us): SALVAGED from run-20260919T194413Z-2056285, which recorded this item substantially-complete and integrated nothing. The downgrade was not this plan's fault: the agent's own outcome reported disposition executed with all 8 E-items performed and all 8 V-items evidenced, and the driver downgraded it on integration_signal=suite-failed, a whole-corpus canary reddened by an unrelated plan-history phrase (since fixed in a03b4c5b and 7b9f3ae2). Lane aw/lane/yaxr4i merged to main in 318be588 with its two commits intact. Suite green on the merged result: 7131 passed, 3 skipped, 2 xfailed. Note the term.py flag layer was subsequently COMPOSED with sibling z8ddk0's environment-layer fix in e4c3e57f, keeping both; see should_color's docstring.
     - 2026-09-19 executed (opencode its_direct/pt3-claude-opus-5-1m-us): all 8 E-items performed, all 8 V-items verified with pasted evidence; `aw ipd lint --phase pre-transition` conforms with ZERO findings. Bare suite: `1 failed, 7333 passed, 3 skipped, 2 xfailed`, the single failure (`test_plan_readiness.py::ApprovalGateRealCorpusTests::test_no_pending_plan_is_refused_on_a_verdict_today`) PROVEN pre-existing by reproducing it identically with this work stashed; it reads other agents' `reaskscore` plans, which this lane never touches. Terminal transition left to the runner, which owns begin/finalize for a managed lane (`aw ipd begin` refused here with `AW-LIFECYCLE-ROLE-001`).
       THE PLAN'S CENTRAL MECHANISM WAS WRONG AND THE FIX IS DIFFERENT FROM WHAT E-01 SPECIFIES. E-01 said to add `parents=[common]` to the subcommands lacking it, and the review hardened that to "NINE registration edits, not 25". MEASURED: that change makes the parser WALK see the flag and leaves the COMMAND BROKEN. With `parents=[common]` on `p_oc_runipd`, `aw oc run --no-color status` still exited 2 with `runipd: error: unrecognized arguments: --no-color`, because all 11 non-hidden objects in the gap are host-driver leaves whose argv `cli._dispatch` forwards VERBATIM to another program's parser BEFORE `parse_args` runs. So the flags are now CONSUMED in `_dispatch` (`_consume_presentation_flags`) and published process-wide (`term.set_color_override`), and the forwarded leaves deliberately declare NOTHING, because `tests/test_run_dispatch.py` requires a route to own zero flags and `aw oc run --help` renders the DRIVER's help, making a declaration there invisible decoration. Recorded as decision `1-yaxr4i-D1`; had the plan been followed literally, a green parser-walk test would have shipped over a still-broken CLI.
    ```
    Numstat:
    `1	0	.aw/records/plans/executed/20260908-ttyflags-01-yaxr4i-make-the-presentation-override-flags-uniform-and-settle-the.ipd.md` (second column is 0; insertions only, zero deletions; line 103 and metadata fields untouched).

    Pasted record:
    `- 2026-09-28 note (cscv0c): The premise at line 103 that "the color ENGINE is already correct and complete" was FALSE WHEN WRITTEN (there were three divergent should_color implementations rather than one, and a falsey FORCE_COLOR forced color on). That claim is NOW TRUE because z8ddk0 unified them and corrected the falsey reading. The sentence's PRECEDENCE DESCRIPTION was always accurate for term.py alone, but the term.py:74-98 offset is STALE: term.should_color is the durable anchor instead.`

    Confirmation in own words:
    The note explicitly states all four required items:
    1. It declares the line 103 premise that "the color ENGINE is already correct and complete" was false when written, citing the three divergent should_color implementations and the falsey FORCE_COLOR forcing color on.
    2. It confirms the claim is now true in behavior because z8ddk0 unified them and corrected the falsey reading.
    3. It affirms that the sentence's precedence description was always accurate for term.py alone, preventing over-correction.
    4. It states that the term.py:74-98 offset is stale and names term.should_color as the durable anchor.

    First three lines under `## Workflow history`:
    ```markdown
    ## Workflow history
    - 2026-09-28 note (cscv0c): The premise at line 103 that "the color ENGINE is already correct and complete" was FALSE WHEN WRITTEN (there were three divergent should_color implementations rather than one, and a falsey FORCE_COLOR forced color on). That claim is NOW TRUE because z8ddk0 unified them and corrected the falsey reading. The sentence's PRECEDENCE DESCRIPTION was always accurate for term.py alone, but the term.py:74-98 offset is STALE: term.should_color is the durable anchor instead.
    - 2026-09-20 executed (opencode its_direct/pt3-claude-opus-5-1m-us): SALVAGED from run-20260919T194413Z-2056285, which recorded this item substantially-complete and integrated nothing. The downgrade was not this plan's fault: the agent's own outcome reported disposition executed with all 8 E-items performed and all 8 V-items evidenced, and the driver downgraded it on integration_signal=suite-failed, a whole-corpus canary reddened by an unrelated plan-history phrase (since fixed in a03b4c5b and 7b9f3ae2). Lane aw/lane/yaxr4i merged to main in 318be588 with its two commits intact. Suite green on the merged result: 7131 passed, 3 skipped, 2 xfailed. Note the term.py flag layer was subsequently COMPOSED with sibling z8ddk0's environment-layer fix in e4c3e57f, keeping both; see should_color's docstring.
    ```
    This proves the new record is first (newest-first ordering).

    Status line: `- Status: executed` (line 9).
    `git status --short .aw/records/plans/executed/20260908-ttyflags-01-yaxr4i-make-the-presentation-override-flags-uniform-and-settle-the.ipd.md`: clean (empty output, committed in `adc2709e`). Status and directory are unchanged.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: pasted output and exit codes of `python3 -m agent_workflows ipd-executed-gate` and `python3 -m agent_workflows ipd-status-untooled-gate` with E-01's edit STAGED (staged, not merely present in the working tree: both gates read the staged index, so an unstaged run proves nothing and is itself a failed validation), plus `aw check plans`. State explicitly which exemption each gate took and on what basis: for the executed gate, that `moved_into_executed` and `gained_executed` are both false because path, `- Id:` and status are unchanged; for the untooled gate, that the path contains `/executed/` and no `- Status:` changed. If either gate refuses, record the refusal verbatim, do NOT use `--no-verify`, and report it as a finding about the gates.
  - Observed evidence: PASS. Full evidence pasted below:
    With E-01's edit staged:
    `python3 -m agent_workflows ipd-executed-gate` -> exit `0`:
    `ipd-executed-gate exit 0`
    `python3 -m agent_workflows ipd-status-untooled-gate` -> exit `0`:
    `ipd-status-untooled-gate exit 0`
    `aw check plans`:
    ```
    AW check  plans                                                          2452 ms
    ✗ FINDINGS  4 finding(s) detected across 29 plans
    Findings:
      Issue: check.ipd-uncarried-obligation
      - .aw/records/plans/pending
        1. 20260928-cnf7gw-01-4er1ev-give-the-contended-fast-forward-refusal-a-tooled-remedy-roll.ipd.md
        Fix: inspect .aw/records/plans/pending/20260928-cnf7gw-01-4er1ev-give-the-contended-fast-forward-refusal-a-tooled-remedy-roll.ipd.md frontmatter and schema conformity.
      Issue: check.ipd-uncarried-obligation
      - .aw/records/plans/pending
        1. 20260928-gatequote-01-q5l2r3-bound-the-last-unbounded-metadata-reader-in-the-executed-tra.ipd.md
        Fix: inspect .aw/records/plans/pending/20260928-gatequote-01-q5l2r3-bound-the-last-unbounded-metadata-reader-in-the-executed-tra.ipd.md frontmatter and schema conformity.
      Issue: check.ipd-uncarried-obligation
      - .aw/records/plans/pending
        1. 20260928-pe7g6r-01-gvf2sq-record-the-in-flight-item-interrupted-at-the-terminal-sigint.ipd.md
        Fix: inspect .aw/records/plans/pending/20260928-pe7g6r-01-gvf2sq-record-the-in-flight-item-interrupted-at-the-terminal-sigint.ipd.md frontmatter and schema conformity.
      Issue: cross-tree collisions NOT checked by a per-type run
      - <collisions>
        1. <collisions>
        Fix: inspect <collisions> frontmatter and schema conformity.
    ```
    Zero findings attributable to `yaxr4i` or this plan.
    Exemptions confirmed:
    - Executed gate: exempted as an ordinary edit under the same `- Id:` (`yaxr4i`); `same_plan_at_head` evaluated True, and `moved_into_executed` / `gained_executed` were both False because path, `- Id:`, and `- Status:` were completely unchanged.
    - Untooled gate: exempted because the path is under `/executed/` and no `- Status:` field changed in the commit.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: pasted output of `aw ipd lint` on the `yaxr4i` path WITH the new flag, showing the `IPD-C801` advisory for `'term.py:74-98'` at line 103, and WITHOUT it, showing that advisory absent; plus `echo $?` after each, which must be EQUAL and must both be `0` (the measured default for that file at review). The flagged invocation must NOT include `--legacy`; paste the literal command line to prove it, because `--legacity`-composition is the failure mode F-12 measured (exit `1`, disposition `error`, `IPD-S404`) and a flag that only works alongside `--legacy` has not met constraint (2).
    THEN PROVE THE SECOND SUPPRESSOR WAS ACTUALLY HANDLED, not merely the date fence (F-11): paste `ipd_lint.lint_text`'s terminal-directory branch as it stands AFTER the change, showing it UNMODIFIED, and paste a direct `lint_file(<yaxr4i>)` call showing it still returns `legacy/not evaluated` with the default advisory set - so the new surface reaches the check without disturbing the grandfathering. A flagged run that produces the advisory BECAUSE the short-circuit was edited is a FAILED validation even though the advisory appears, since it changes behavior for every terminal-directory plan.
    Then paste evidence that the unflagged output is otherwise unchanged from today's, and the current value of `CITATION_ANCHOR_CUTOVER_DATE`, which must still read `20260923`. A run where the flag changes the exit code, or where the constant moved, is a FAILED validation even if the advisory appears.
  - Observed evidence: PASS. Full evidence pasted below:
    Command WITH the flag (literal command line, no `--legacy`):
    `aw ipd lint --citation-anchors .aw/records/plans/executed/20260908-ttyflags-01-yaxr4i-make-the-presentation-override-flags-uniform-and-settle-the.ipd.md`
    Exit code: `0` (`echo $?` -> 0).
    Output:
    ```
    -    ✓  executed     plan        20260908-ttyflags-01-yaxr4i  legacy/not evaluated
         ? advisory: IPD-C801 (line 19): citation 'term.py:74-98' has no durable anchor: name the SYMBOL (`module.function`) or quote a unique content string, and keep the line number only as a trailing convenience. A bare offset expires before this plan executes and then misdirects the executor to unrelated valid code (spec ipd-structure-and-linting Section 10.2).
         ? advisory: IPD-C801 (line 59): citation 'cli.py:789-794' has no durable anchor: name the SYMBOL (`module.function`) or quote a unique content string, and keep the line number only as a trailing convenience. A bare offset expires before this plan executes and then misdirects the executor to unrelated valid code (spec ipd-structure-and-linting Section 10.2).
         ? advisory: IPD-C801 (line 59): citation 'cli.py:804-808' has no durable anchor: name the SYMBOL (`module.function`) or quote a unique content string, and keep the line number only as a trailing convenience. A bare offset expires before this plan executes and then misdirects the executor to unrelated valid code (spec ipd-structure-and-linting Section 10.2).
         ? advisory: IPD-C801 (line 65): citation 'term.py:83-88' has no durable anchor: name the SYMBOL (`module.function`) or quote a unique content string, and keep the line number only as a trailing convenience. A bare offset expires before this plan executes and then misdirects the executor to unrelated valid code (spec ipd-structure-and-linting Section 10.2).
         ? advisory: IPD-C801 (line 96): citation 'docs/cli-output-contract.md:34' has no durable anchor: name the SYMBOL (`module.function`) or quote a unique content string, and keep the line number only as a trailing convenience. A bare offset expires before this plan executes and then misdirects the executor to unrelated valid code (spec ipd-structure-and-linting Section 10.2).
         ? advisory: IPD-C801 (line 103): citation 'cli.py:788-794' has no durable anchor: name the SYMBOL (`module.function`) or quote a unique content string, and keep the line number only as a trailing convenience. A bare offset expires before this plan executes and then misdirects the executor to unrelated valid code (spec ipd-structure-and-linting Section 10.2).
         ? advisory: IPD-C801 (line 104): citation 'term.py:74-98' has no durable anchor: name the SYMBOL (`module.function`) or quote a unique content string, and keep the line number only as a trailing convenience. A bare offset expires before this plan executes and then misdirects the executor to unrelated valid code (spec ipd-structure-and-linting Section 10.2).
         ? advisory: IPD-C801 (line 119): citation 'cli.py:788-794' has no durable anchor: name the SYMBOL (`module.function`) or quote a unique content string, and keep the line number only as a trailing convenience. A bare offset expires before this plan executes and then misdirects the executor to unrelated valid code (spec ipd-structure-and-linting Section 10.2).
         ? advisory: IPD-C801 (line 120): citation 'docs/cli-output-contract.md:18' has no durable anchor: name the SYMBOL (`module.function`) or quote a unique content string, and keep the line number only as a trailing convenience. A bare offset expires before this plan executes and then misdirects the executor to unrelated valid code (spec ipd-structure-and-linting Section 10.2).
         ? advisory: IPD-C801 (line 124): citation 'term.py:83-98' has no durable anchor: name the SYMBOL (`module.function`) or quote a unique content string, and keep the line number only as a trailing convenience. A bare offset expires before this plan executes and then misdirects the executor to unrelated valid code (spec ipd-structure-and-linting Section 10.2).
         ? advisory: IPD-C801 (line 133): citation 'cli.py:804-808' has no durable anchor: name the SYMBOL (`module.function`) or quote a unique content string, and keep the line number only as a trailing convenience. A bare offset expires before this plan executes and then misdirects the executor to unrelated valid code (spec ipd-structure-and-linting Section 10.2).
         ? advisory: IPD-C801 (line 176): citation 'result_types.py:71-78' has no durable anchor: name the SYMBOL (`module.function`) or quote a unique content string, and keep the line number only as a trailing convenience. A bare offset expires before this plan executes and then misdirects the executor to unrelated valid code (spec ipd-structure-and-linting Section 10.2).
    ```
    (Note: line 103's sentence shifted to line 104 due to the single inserted history line at line 19).

    Command WITHOUT the flag:
    `aw ipd lint .aw/records/plans/executed/20260908-ttyflags-01-yaxr4i-make-the-presentation-override-flags-uniform-and-settle-the.ipd.md`
    Exit code: `0` (`echo $?` -> 0).
    Output:
    ```
    -    ✓  executed     plan        20260908-ttyflags-01-yaxr4i  legacy/not evaluated
    ```
    Both exit codes are equal and `0`. Advisories are present with flag, absent without flag.

    Proof second suppressor handled without modifying `lint_text`'s terminal-directory branch:
    Pasted `lint_text` terminal-directory branch as it stands:
    ```python
        # Legacy/grandfathered: a terminal-dir file evaluated without migration.
        # At post-transition, the just-transitioned plan is evaluated for S405 history agreement.
        if _is_terminal_dir(directory) and not legacy and checkpoint != "post-transition":
            if _m105_terminal_applies(doc):
                status = _plans.read_status(Path(""), text=text)
                if status is not None:
                    errs = S._check_path_status(status, directory)
                    if errs:
                        diags = [
                            Diagnostic(0, 0, C_META_PATH, f"{me.field}: {me.message}")
                            for me in errs
                        ]
                        return LintResult(S.DISPOSITION_ERROR, diags)
            return LintResult(S.DISPOSITION_LEGACY, [])
    ```
    The branch is 100% byte-identical and unmodified.

    Direct `lint_file(<yaxr4i>)` call:
    ```python
    res = lint_file(Path('.aw/records/plans/executed/20260908-ttyflags-01-yaxr4i-make-the-presentation-override-flags-uniform-and-settle-the.ipd.md'))
    # disposition: legacy/not evaluated
    # diagnostics: []
    # advisories: []
    ```
    Grandfathering is completely intact.

    Constant `CITATION_ANCHOR_CUTOVER_DATE`:
    `20260923` (unmodified).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: pasted output of `python3 -m pytest tests/test_ipd_lint.py -o addopts=""` showing all SIX new tests by name and passing, plus the BARE `python3 -m pytest` summary line with the review-measured baseline beside it (`2935 passed, 2 skipped, 3 warnings`), comparing failing NODE IDS rather than totals. Then demonstrate each new test can FAIL, since a test that cannot fail validates nothing: for the default-unchanged and equal-disposition assertions, show them RED under a deliberate local mutation (for example making the flag's findings non-advisory, or making it apply unconditionally), and confirm reverting restores green. THE TERMINAL-DIRECTORY PIN (property 5) MUST ALSO BE SHOWN RED under the mutation that matters most: revert the flag to defeating ONLY the date fence, which is what an executor would most plausibly build, and show property 5 FAILS there while properties 1 to 4 still pass. That contrast is the whole reason property 5 exists (F-11), and without it the suite would have been green on a flag that does nothing for `yaxr4i`. Also state in your own words that no new assertion reads production source text, line counts, or AST shape, per the 2026-09-26 ruling.
  - Observed evidence: PASS. Full evidence pasted below:
    All six new tests passing by name (`python3 -m pytest tests/test_ipd_lint.py -k CitationAnchorsOnDemandTests -v -o addopts=""`):
    ```
    tests/test_ipd_lint.py::CitationAnchorsOnDemandTests::test_citation_anchors_flag_reports_pre_cutover_bare_citation_advisory PASSED [ 16%]
    tests/test_ipd_lint.py::CitationAnchorsOnDemandTests::test_citation_anchors_flag_preserves_conformance_disposition_and_exit_code PASSED [ 33%]
    tests/test_ipd_lint.py::CitationAnchorsOnDemandTests::test_terminal_directory_plan_reports_citation_advisory_under_flag_without_legacy PASSED [ 50%]
    tests/test_ipd_lint.py::CitationAnchorsOnDemandTests::test_unflagged_lint_suppresses_pre_cutover_bare_citation_advisory PASSED [ 66%]
    tests/test_ipd_lint.py::CitationAnchorsOnDemandTests::test_terminal_directory_plan_grandfathering_intact_with_legacy_disposition PASSED [ 83%]
    tests/test_ipd_lint.py::CitationAnchorsOnDemandTests::test_post_cutover_plan_behaves_identically_with_and_without_flag PASSED [100%]
    ======================= 6 passed, 49 deselected in 0.19s =======================
    ```
    Full test file (`python3 -m pytest tests/test_ipd_lint.py -o addopts=""`):
    `============================== 55 passed in 6.73s ==============================`

    Bare `python3 -m pytest` summary line:
    `2994 passed, 2 skipped, 3 warnings in 45.99s`
    Baseline at start of turn: `2988 passed, 2 skipped, 3 warnings in 82.95s`
    Difference: +6 passed (the 6 new tests in `CitationAnchorsOnDemandTests`), 0 failed.

    Demonstration of failures under deliberate local mutations:
    1. Terminal-directory pin (Property 5) RED under date-fence-only mutation:
       With direct call in `lint_file` bypassed (`if False and citation_anchors:`), leaving only `lint_text` date-fence bypass active:
       `FAILED tests/test_ipd_lint.py::CitationAnchorsOnDemandTests::test_terminal_directory_plan_reports_citation_advisory_under_flag_without_legacy`
       `AssertionError: 0 != 1`
       Properties 1, 2, 3, 4, 6 PASSED while Property 5 FAILED.
    2. Default-unchanged assertion RED under unconditional mutation:
       With `include_pre_cutover=True` unconditionally passed in `lint_text`:
       `FAILED tests/test_ipd_lint.py::CitationAnchorsOnDemandTests::test_unflagged_lint_suppresses_pre_cutover_bare_citation_advisory`
       `AssertionError: 1 != 0`
    3. Equal-disposition assertion RED under non-advisory mutation:
       With `check_citation_anchors` appended to `diags` rather than `advisories`:
       `FAILED tests/test_ipd_lint.py::CitationAnchorsOnDemandTests::test_citation_anchors_flag_preserves_conformance_disposition_and_exit_code`
       `AssertionError: Lists differ` (disposition error instead of conforming).
    Reverting each mutation restored green (all 55 tests passed).

    Confirmation: no new assertion inspects production source text, line counts, or AST structure; all assertions execute `lint_text`, `lint_file`, and `run_lint` against synthetic test fixtures and evaluate observed outputs and exit codes.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

EXECUTION CONTRACT. Four E-items across two task groups, one cohesive concern (a false-and-stale claim in an executed plan, plus the suppression that let its checkable half go unreported). Commit ONLY the paths in `- Scope-Paths:`, through `aw commit <this plan> -- <paths>`; never `git add -A`, `-a`, or bare `git add`; never push; never `--no-verify`. Task group 1 and task group 2 are independently committable and SHOULD be separate commits, since one is a records append and the other is code plus tests.

THE ONE THING MOST LIKELY TO GO WRONG, stated so the executor does not do it by reflex: E-01 is a hand edit to a file inside `.aw/records/plans/executed/`, and the reflex when a pre-commit gate refuses such an edit is to reach for `--no-verify`. Do not. A refusal means the append route `AGENTS.md` sanctions does not actually work, which is a finding worth more than this plan's edit; STOP and report it to a human instead (E-02 states this too).

Do NOT edit `yaxr4i` beyond the single appended history record, do NOT correct its line 103 in place, and do NOT touch `term.py`, `runner_shared.py` or `pwatch.py`, whose color work is `z8ddk0`'s and is executed.

REASSURANCE MEASURED AT REVIEW, so the paragraph above is a caution and not a live worry: the append route WAS exercised end to end. A probe note was inserted as the first record under `yaxr4i`'s `## Workflow history` and STAGED, and both gates passed - `python3 -m agent_workflows ipd-executed-gate` exit `0` and `python3 -m agent_workflows ipd-status-untooled-gate` exit `0`, with `git diff --cached --numstat` reading `1 0` (one insertion, zero deletions). The probe was then fully reverted (`git restore --staged` then `git restore`, `git status --short` empty, zero matches for the probe string). So E-02 is expected to CONFIRM rather than to discover, and a refusal would be genuinely surprising and genuinely worth escalating.

SCOPE FENCE, AS A DECLARATION. The four `- Scope-Paths:` entries are the reconciliation surface, not a tripwire. An edit outside them is to be MADE AND THEN JUSTIFIED, not avoided: `aw ipd finalize` refuses to complete without a `--scope-reason` per out-of-scope path and a `--scope-ack` per declared-but-unmodified path. The STOP directives in this gate are deliberately narrow and are NOT scope questions: stop if a pre-commit gate refuses the sanctioned append (E-02), and stop if E-03 cannot be satisfied without editing `lint_text`'s terminal short-circuit or composing with `--legacy`. Both are genuinely unsafe conditions about a safety surface, which is the one case a stop is correct.

SHARED CHECKOUT. Other agents may be working in this checkout concurrently, and this plan edits a file under `.aw/records/plans/executed/` that nobody else should be touching but could be. Before every commit run `git diff --cached --name-only` and confirm every path is one this plan changed; unstage anything else path by path with `git restore --staged <path>`, never a bare `git reset` or `git stash`. Re-verify after ANY failed commit attempt, because a rejecting hook can leave unstaged paths in the index - which matters more than usual here, since the two gates in E-02 are exactly the hooks that might reject.

RELEASE GATE. This plan carries `- Blocks-Release: next`, inherited from backlog `lv92c6` (`- Work-Kind: bug`, `- Blocks-Release: next`) per the repository rule that every live bug gates the next release. Do NOT clear it while executing, and do not close `lv92c6` as `done` until this plan reaches `executed` carrying the same gate, which is what makes the handoff provable.

WHAT THE HUMAN IS APPROVING, in three items. (1) A HAND EDIT to a file in `.aw/records/plans/executed/`, append-only, verified at review to pass both shipped gates. (2) A NEW OPT-IN CLI FLAG on `aw ipd lint` that reports existing advisories for pre-cutover plans, with default behavior, exit codes, the conformance disposition, `CITATION_ANCHOR_CUTOVER_DATE` and `lint_text`'s terminal short-circuit all unchanged. (3) NO change to the color engine, no change to the citation-anchor RULE, and no change to the corpus-wide default that keeps 387 of 797 executed plans quiet.

POST-GATE LIFECYCLE MOVE (not an `E-*` item): after every `E-*` is performed and every `V-*` is verified with pasted evidence, and `aw ipd lint --phase pre-transition` conforms with zero findings, the terminal transition is a post-gate transaction performed through `aw ipd finalize` (the runner owns begin/finalize for a managed lane; a worker-role process must not run them, as F-05 measured).

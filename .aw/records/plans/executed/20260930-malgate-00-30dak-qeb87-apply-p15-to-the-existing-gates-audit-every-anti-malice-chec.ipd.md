---
id: 30dak-qeb87
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/30dak-qeb87.jsonl; use `aw show 30dak-qeb87`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Apply P15 to the existing gates: audit every anti-malice check and keep, simplify, or delete each

## Concern

GUIDING_PRINCIPLES P15 was added on 2026-09-26 ("we guard against honest mistakes, never against a malicious agent") and nothing has yet applied it BACKWARDS to the mechanisms that already ship. P15 closes by obliging any review that touches a gate to keep it, simplify it, or delete it, but a principle applied only at the next accidental touch leaves the existing machinery in place indefinitely, and that machinery has already cost real recovery time: the per-run driver token blocked a human's own feature worktree while its own honest-limits note conceded a same-user agent could read the token file (measured 2026-09-26). Backlog `49hen-xon89` asks for the deliberate sweep, and authoring measured that it cannot be one plan. It needs a RECORD (two of the four decision classes leave no diff at all, so an audit whose only output is code changes cannot show what was considered and kept), it needs a CODE DELETION whose safety rests on a caller census (nine predicates, zero product callers, and a pinning test that turns out not to exist), and it needs a COMMENT REFRAMING whose main hazard is the opposite of the obvious one (the anti-malice vocabulary is densest in the comments that are already compliant). Those three have different subjects, different risks, and different validation shapes.

## Scope

Orchestrate three children that together apply P15 to the shipped gates: `70wuk-cag59` writes the durable audit record enumerating every mechanism with its keep / simplify / delete decision and evidence, `33zec-zus68` deletes the five unowned raising predicates in `wtiso_gate` plus the dangling test citations that claim they are pinned and amends spec `50wuq-buw14` accordingly, and `56kip-yoh65` reframes the comment sites whose stated justification for a mechanism is a hostile agent. This plan holds ORCHESTRATION ONLY: every deliverable belongs to a child, and this file contributes no code, no test, no record and no spec edit of its own. EXCLUDES, in every child without exception: the driver attestation token and the `lane_worktree_active` location guess (designed in backlog `63faz-gir86`), re-deciding the four items backlog `49hen-xon89` marks ALREADY DECIDED, rewording any honest-limit disclaimer that names a hostile agent in order to deny protecting against one, and restoring any test file deleted by the 2026-09-24 suite trim.

## Goal

Apply P15 to every gate that already ships, once and deliberately, leaving a durable record of what was
kept, what was simplified, what was deleted, and why.

WHY THIS IS A SET AND NOT ONE PLAN, since that is the decision this file exists to justify. The three
children are not phases of one change; they are three different kinds of work.

- `70wuk-cag59` produces a RECORD and changes no behavior. It is the item's first named output, and it is the only
  artifact that can show a KEEP decision, because a KEEP produces no diff. Its validation is the completeness
  of an enumeration, and it adds no test by design.
- `33zec-zus68` DELETES SHIPPED CODE and amends an approved spec. Its safety rests entirely on an AST caller
  census, so its first item is a hard gate that stops the whole Set if a real caller is found. Its validation
  is a full suite run plus a behavioral test for the one property that must survive the deletion.
- `56kip-yoh65` edits COMMENTS ONLY and can add no conforming test at all, because the only test for a reworded
  docstring is the text pin GUIDING_PRINCIPLES P16 forbids. Its validation is its diffs plus an unchanged
  suite.

Merging them would produce a plan whose deletion is validated by a records document, whose comment edits sit
in the same commit as a spec amendment, and whose single hard gate governs work that does not depend on it.
Splitting them also lets the lowest-risk member carry a lower priority honestly.

THE SEQUENCING, and the one edge that is real. `70wuk-cag59` goes FIRST because both remediation children cite its
audit record by `<id6>` as the evidence for their decisions: a deletion explained only by a commit message is
exactly the unexplained removal this Set exists to avoid. `33zec-zus68` goes second and declares
`executed:70wuk-cag59`. `56kip-yoh65` goes last and declares both, because Order 02 deletes prose from `wtiso_gate`
that a naive wording sweep would otherwise try to reframe, so running Order 03 first would produce an edit to
a file about to be deleted. No child depends on backlog `63faz-gir86`, deliberately: Order 03's E-02 checks
`63faz-gir86`'s landed state and reconciles either way, and declaring the edge would block a comment fix behind a
release-gating behavior change.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: run the Set in order

- [ ] E-01 CONFIRM 70wuk-cag59 REACHED executed
  - Depends on: none
  - Expected outcome: `70wuk-cag59` reads `- Status: executed` on disk and is in `.aw/records/plans/executed/`, with every `V-*` carrying concrete pasted evidence.
  - Execution state: pending
  Order 01 writes the durable audit record: every anti-malice mechanism enumerated with its keep / simplify / delete decision, the evidence measured for it, and its carrier. It MUST be first, and the reason is mechanical rather than stylistic: Orders 02 and 03 both cite the record by `<id6>` as the evidence for what they remove and reword, and Order 03's E-01 takes the record's SIMPLIFY rows as the starting point for its own census. Its E-01 is also the Set's hard gate: it measures the `wtiso_gate` caller census, and a real product caller there makes Order 02 unsafe.

- [ ] E-02 CONFIRM 33zec-zus68 REACHED executed
  - Depends on: E-01
  - Expected outcome: `33zec-zus68` reads `- Status: executed` on disk and is in `.aw/records/plans/executed/`, with every `V-*` carrying concrete pasted evidence.
  - Execution state: pending
  Order 02 deletes the five unowned raising predicates, the helper that builds their error, and the error codes no surviving surface names; re-homes the one constant `lane_containment` actually imports so the import does not dangle; strikes the three citations to two deleted test files; and amends spec `50wuq-buw14`, whose R6.2 and A16 require the raising behavior being removed. It declares `executed:70wuk-cag59` in its own front matter. It is the only child that changes shipped code, and the only one that amends a spec.

- [ ] E-03 CONFIRM 56kip-yoh65 REACHED executed
  - Depends on: E-02
  - Expected outcome: `56kip-yoh65` reads `- Status: executed` on disk and is in `.aw/records/plans/executed/`, with every `V-*` carrying concrete pasted evidence.
  - Execution state: pending
  Order 03 reframes the comment sites whose stated justification for a mechanism is a hostile agent, so each states the honest mistake it actually catches. It declares `executed:70wuk-cag59, executed:33zec-zus68`: the first because it consumes the audit's SIMPLIFY rows, the second because Order 02 deletes `wtiso_gate` prose that this child would otherwise try to reframe. Comment and docstring text only; it adds no test by design, since the only test for a reworded docstring is the text pin P16 forbids.

## Child IPDs, sequence, and dependencies

| Order | Id | Title | Depends on | Why this order |
|---|---|---|---|---|
| 01 | `70wuk-cag59` | Record the P15 gate audit: every anti-malice mechanism with its keep, simplify or delete decision and evidence | none | The item's first named output, and the only artifact that can show a KEEP (which produces no diff). Both siblings cite its `<id6>` as their evidence, and its caller census is the Set's hard gate. |
| 02 | `33zec-zus68` | Delete the five unowned raising predicates in `wtiso_gate` and the dangling test citations that claim they are pinned | `executed:70wuk-cag59` | The only child that changes shipped code and amends a spec. Needs the audit's DELETE decision recorded first so the removal is explained by a citable record rather than a commit message. |
| 03 | `56kip-yoh65` | Reframe every determined same-user and malicious agent justification as the honest-mistake guard it actually is | `executed:70wuk-cag59`, `executed:33zec-zus68` | Comment-only and lowest risk, so last. Depends on Order 02 because that child deletes `wtiso_gate` prose a wording sweep would otherwise reframe in a file about to be deleted. |

## Completion criteria (the whole Set is done only when)

All five must hold. Each is falsifiable from artifacts on disk. All three children are `executed`, and each criterion leads with the child that performs it.

1. [Owner: 70wuk-cag59, 33zec-zus68 and 56kip-yoh65] ALL THREE CHILDREN READ `executed` ON DISK, in `.aw/records/plans/executed/`, each with every `V-*`
   carrying concrete pasted evidence rather than a placeholder. The directory is the harder-to-forge signal
   and is checked alongside the status field.
2. [Owner: 70wuk-cag59] THE AUDIT RECORD EXISTS AND IS RESOLVABLE BY `<id6>` through the research manifest, and it classifies
   EVERY enumerated mechanism into exactly one of KEEP, SIMPLIFY, DELETE or ALREADY-DECIDED, with evidence
   for each and a carrier for each SIMPLIFY and DELETE.
3. [Owner: 70wuk-cag59 (the record), 33zec-zus68 and 56kip-yoh65 (the actions)] EVERY SIMPLIFY OR DELETE ROW IN THAT RECORD HAS AN ACTOR: it was acted on by `33zec-zus68` or `56kip-yoh65`, or it
   names a carrier outside this Set (`63faz-gir86`, `58fuz-ger59`, `67hiw-cut48`). A row with a disposition and no actor
   means the Set completed while leaving its own stated work undone, and is the single most likely way this
   Set finishes wrongly.
4. [Owner: 33zec-zus68 (token form) and 56kip-yoh65 (the last child, whose integration `b01247ab7` the runner merge-revalidated on the combined tree); performed, nothing outstanding] NO USER-VISIBLE BEHAVIOR CHANGED. Evidenced by `33zec-zus68`'s demonstration that the preserved missing-input
   token form renders byte-identically before and after its move, plus a bare `python3 -m pytest` on a tree
   containing all three children's commits. CORRECTED AT REVIEW 2026-10-07 (PR-501): the authored evidence was
   "each child's own bare summary line pasted against its pre-execution baseline", and measured on disk NO child's
   `V-*` block carries a full-suite summary line (`33zec-zus68` V-06 pastes a 4-test targeted run; the only full-suite
   figures in any child are review-time baselines in workflow history). Executed records cannot be edited, so the
   suite half is satisfied by the Set-level measurement recorded under Cross-IPD validation instead.
5. [Owner: 33zec-zus68 and 56kip-yoh65 (each scoped away from the three sites)] NOTHING P15 REQUIRES KEPT WAS REMOVED. `runner_shared`'s pre-work-baseline banner,
   `host_sandbox_profile`'s docstring, and `attention_contract`'s `--by-human` note are unmodified by every
   child, and no test deleted by the 2026-09-24 suite trim was restored in any form.

## Cross-IPD validation

These four checks span the children. All three children are `executed`, and each check was MEASURED on 2026-10-07 against the tree they produced, so nothing is left for a retirement to skip. Each states its result first and its original wording after.

- [Owner: 56kip-yoh65 (last child; combined tree). Measured 2026-10-07 at review, HEAD `ba977bc5e`: holds, nothing outstanding] SET-LEVEL SUITE (criterion 4, added by PR-501). Bare `python3 -m pytest` on a tree containing `9f70eda69` (`33zec-zus68`) and `bb0d7c7a1` (`56kip-yoh65`): `5219 passed, 2 skipped, 3 warnings in 138.58s (0:02:18)`, 256 deselected. No failure, so no baseline adjudication is needed. (Replaces the per-child suite lines criterion 4 originally cited, which no child recorded.)
- [Owner: 70wuk-cag59 (record), 33zec-zus68 and 56kip-yoh65 (actions). Measured 2026-10-07: holds, nothing outstanding] AUDIT-TO-ACTION RECONCILIATION (criterion 3). Audit record `86rob-qan26` assigns its 12 DELETE rows (rows 1-10, 12, 13; the record's own summary says "11", a miscount, PR-503) and the constant re-homing to `33zec-zus68` and its two comment rewordings to `56kip-yoh65`; on disk `agent_workflows/wtiso_gate.py` is deleted, `AW_MISSING_INPUT` is defined in `lane_containment.py`, and neither quoted anti-malice phrase remains under `agent_workflows/`. (Originally: read Order 01's record and Orders 02 and 03's diffs together and confirm every SIMPLIFY and DELETE row maps to an edit or a named external carrier.)
- [Owner: 33zec-zus68 and 56kip-yoh65 (each scoped away from the three sites). Measured 2026-10-07: holds, nothing outstanding] DISCLAIMER FENCE (criterion 5). The commits of `33zec-zus68` and `56kip-yoh65` change zero lines in `host_sandbox_profile.py`, `attention_contract.py` and `runner_shared.py`, and `runner_shared`'s "THE TARGET IS SLOPPINESS, NOT MALICE" banner is present. (Originally: confirm from the combined diff that none of the three compliant sites was touched.)
- [Owner: 33zec-zus68 (the one amending child). Measured 2026-10-07: holds, nothing outstanding] SPEC SURFACE. The only `.spec.md` either child's commits touch is spec `50wuq-buw14`, in `33zec-zus68`'s commit. (Originally: confirm exactly one child amended a spec and no other `.spec.md` changed.)

## Project conventions discovered (Step 0)

- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone (spec `ipd-structure-and-linting` Section 10.2; advisory `IPD-C801`). Every citation in this Set is by symbol or quoted string; `19313eed` is a durable sha.
- AN ORCHESTRATOR HOLDS ORCHESTRATION, NOT WORK OF ITS OWN (AGENTS.md). This file's three `E-*` items are child-confirmation items and nothing else: no deliverable, no baseline established before a child runs, no records reconciliation afterwards. That is deliberate and is what makes the runner's retirement of this plan honest, since a rollup SKIPS the pre-transition E/V checkpoint on the premise that a parent's items are performed by nobody. Every deliverable in this Set is owned by a child, and the orchestrator-coverage gate should find no work here that no child covers.
- A PLAN MAY AMEND A SPEC AND MUST DECLARE IT (AGENTS.md). Exactly one child amends a spec: `33zec-zus68` declares `.aw/records/specs/approved/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md` in its own `- Scope-Paths:`, because deleting the raising predicates contradicts that spec's R6.2 and acceptance A16 as literally written. This orchestrator declares no spec and no code path.
- TESTS MUST EXERCISE BEHAVIOR, NOT CODE STRUCTURE (AGENTS.md; GUIDING_PRINCIPLES P16). Load-bearing across the whole Set rather than in one child. The test this Set deletes the citations to was ITSELF a structure pin (it asserted a zero-caller state "structurally"), the obvious test for Order 02 would be "assert the symbol is gone", and the obvious test for Order 03 would be "assert the docstring says X". All three are forbidden, so each child states what replaces them.
- RESEARCH IS TOOL-NAMED, TOOL-INDEXED, AND CITED BY `<id6>` (AGENTS.md; GUIDING_PRINCIPLES P5). Order 01 creates its record with `aw research new` and refreshes the manifest with `aw research index`, never by hand, which is why its `- Scope-Paths:` carries a glob rather than a guessed filename.
- COMMENTS AND PLANS ARE NOT USER-FACING PROSE (GUIDING_PRINCIPLES P13). The no-dash style convention does not apply to any artifact this Set edits (code comments, docstrings, plans, a research record), so no effort is spent on it.

## Findings

| # | Finding | Evidence | Consequence for this Set |
|---|---|---|---|
| F-1 | The pinning test the backlog item relies on does not exist | `tests/test_containment_predicates.py` and `tests/test_wtiso_adversarial.py` both absent; `git show --stat 19313eed` lists both as deleted | The item's "Pinned by" premise is false. Order 02 shrinks to an unpinned deletion and gains a citation strike; recorded in Order 01's audit |
| F-2 | All nine `wtiso_gate` predicates have zero product callers, not only the five raising stubs | AST walk of every `.py` outside the module: the sole import anywhere is `AW_MISSING_INPUT` into `lane_containment` | Widens Order 02's subject to the module's whole disposition, and makes its caller census the Set's hard gate |
| F-3 | The anti-malice vocabulary is DENSEST in the sites that are already P15-compliant | `runner_shared`'s baseline banner ("THE TARGET IS SLOPPINESS, NOT MALICE"), `host_sandbox_profile` ("explicitly NOT a boundary against a MALICIOUS same-user worker"), `attention_contract` ("NOT anti-malice crypto") | Inverts Order 03 from a sweep into a classification, and makes 'do not reword the disclaimers' an explicit fence in every child |
| F-4 | Two of the four decision classes leave NO diff in the tree | A KEEP produces no change; an ALREADY-DECIDED item produces no change | Justifies Order 01 existing at all: without the record, the Set's output would be deletions whose rationale lives only in commit messages |
| F-5 | One spec names the module and requires the behavior being deleted | `50wuq-buw14` constraints ("the designated home ... a fail-loud skeleton by design"), R6.2, and A16 ("each unimplemented one still raises naming its owner") | Order 02 must amend the spec in the same change; no other child touches a spec |
| F-6 | The item's four ALREADY-DECIDED entries are all still accurate | The driver token is owned by `63faz-gir86` D1; `--by-human`, the suite baseline and the opt-in sandbox are KEEP per the item and independently confirmed by F-3 | No child re-litigates them; Order 01 records each with its prior decision and citation |
| F-7 | This dangling-citation defect class is already recorded twice, from the same commit | Backlog `58fuz-ger59` (five doc citations) and backlog `67hiw-cut48` (nine `runner_shared` citations), both citing `19313eed` | The Set cites both rather than filing a third, and Order 02 strikes only the citations inside code it deletes |

## Proposed changes (ordered, validatable)

1. Confirm `70wuk-cag59` reached `executed`: the audit record exists, is indexed, and every mechanism carries a decision and evidence (E-01).
2. Confirm `33zec-zus68` reached `executed`: the predicates and unreferenced codes are gone, the consumed constant is re-homed with a byte-identical token form, the dangling citations are struck, and spec `50wuq-buw14` is amended (E-02).
3. Confirm `56kip-yoh65` reached `executed`: the justification sites are reframed, every genuine limitation preserved, and no disclaimer touched (E-03).

## Deferred / out of scope (with reason)

- THE DRIVER ATTESTATION TOKEN, `verify_driver_attestation`, `DRIVER_ATTEST_ENV`, and `lane_worktree_active`'s location guess. The largest anti-malice mechanism in the tree, and backlog `49hen-xon89` marks it ALREADY DECIDED and explicitly out of scope; its replacement is designed in backlog `63faz-gir86` D1/D2, which carries `Blocks-Release: next`. Order 01 records it with that disposition so the audit does not read as having missed it.
  - Carrier: 63faz-gir86
- RE-DECIDING `--by-human`, THE SUITE-BASELINE ADJUDICATION, AND THE OPT-IN HARDENED SANDBOX. The item marks all three KEEP, and F-3 independently measured the first two as P15's own cited model. Recording them is in scope (Order 01); reopening them is not.
  - Carrier-Declined: Nothing is owed because no latent work exists. Each is already in the state P15 wants, and filing an item would assert the repository intends to revisit a decision it does not.
- THE DANGLING CITATIONS OUTSIDE THE CODE THIS SET DELETES (F-7). Filed and itemized already, by line, in two separate items.
  - Carrier: 58fuz-ger59, 67hiw-cut48
- RESTORING ANY TEST DELETED BY THE SUITE TRIM. Refused on a maintainer ruling rather than deferred: the 2026-09-28 ruling recorded on backlog `67hiw-cut48` says code-pinning guards deleted in the trim "will not be restored" and stale comments should "simply remove references to them without seeking to restore code pins". F-1's `wtiso_gate` pin was exactly such a guard, since it asserted a zero-caller state structurally.
  - Carrier-Declined: Nothing is owed because there is no latent work, only a constraint measured as withdrawn. Filing it would assert the repository intends to restore a pin its maintainer has ruled against and which AGENTS.md and P16 forbid.
- RE-IMPLEMENTING ANY DELETED PREDICATE AS A WORKING GATE. `check_hook_bypass` calls the driver-side re-check "an open gap" and `check_protected_refs` names snapshot diffing as absent, so each reads as unfinished work. Under P15 they are rejected designs rather than gaps: each targets an agent deliberately evading a gate, and P15 records such defenses as "futile by construction".
  - Carrier-Declined: Nothing is owed because filing a carrier would assert the repository intends to build a mechanism its own guiding principle forbids. Order 01's audit records the DELETE decision and its reasoning, which is the durable answer to a future reader who finds the gap.
- A DETERMINISTIC CHECKER RULE FLAGGING NEW ANTI-MALICE JUSTIFICATIONS. Attractive under GUIDING_PRINCIPLES P11 and refused on this Set's own measurement: F-3 shows the vocabulary is densest in the COMPLIANT sites, so a pattern rule would fire overwhelmingly on correct code, and the justification-versus-disclaimer distinction is a judgement made by reading.
  - Carrier-Declined: Nothing is owed because this is a rejected design rather than latent work. Filing it would imply the repository intends to build a rule whose false-positive behavior its own measurement predicts.

- AUDIT RECORD `86rob-qan26` CURATION (PR-503, PR-504, both measured at review 2026-10-07). Its summary says "DELETE: 11 items" while its table carries 12 DELETE rows (rows 1-10, 12, 13), and it is still `status: todo` although executed plans cite it, which `aw research index --check` reports as `stale-state-to-promote`. Neither affects any child's action or criterion 3: every row, counted either way, names an actor. Both are amendments to a research record (permitted without breaking the id6, GUIDING_PRINCIPLES P5), not work this orchestrator performs.
  - Carrier-Declined: Nothing is owed by this Set. The status is surfaced continuously by `aw research index --check`, whose remedy is `aw research promote`, and the miscount is cosmetic with the table authoritative; filing an item would duplicate a checker that already tracks the first and overstate the second.

## Scope check

- Over-scope: none. This file declares ONLY itself, which is the correct declaration for a plan that performs no product change: it holds three child-confirmation items and a child table, and contributes no code, test, record or spec edit. Every deliverable is owned by a child, so the orchestrator-coverage gate should find no work here that no child covers.
- Under-scope: no code path, test path, spec path or records path is declared here, deliberately. `agent_workflows/wtiso_gate.py`, `agent_workflows/lane_containment.py`, spec `50wuq-buw14` and the new token test belong to `33zec-zus68`; `agent_workflows/ipd_lifecycle.py` and `agent_workflows/orchestrate_isolation.py` belong to `56kip-yoh65`; the research record and its manifest belong to `70wuk-cag59`. Each child declares its own fence, so a scope reconciliation at finalize measures the right file set per item rather than one union that hides which child changed what.

## Required tests / validation

- THIS PLAN RUNS NO TEST OF ITS OWN, because it performs no product change; each child carries its own test obligations and its own evidence. The one Set-level suite run (PR-501) was performed by the 2026-10-07 review and is recorded under Cross-IPD validation as a measurement, not as an obligation of this plan. Stated explicitly so the runner's retirement of this plan is not read as an untested transition: retirement is gated on every child reaching `executed`, and each child's own pre-transition checkpoint is where the evidence lives.
- E-01 is satisfied by `70wuk-cag59` on disk in `.aw/records/plans/executed/` with `- Status: executed`, its audit record present and resolvable by `<id6>` through the research manifest.
- E-02 is satisfied by `33zec-zus68` on disk in `.aw/records/plans/executed/` with `- Status: executed`, its byte-identical token form and passing token test pasted in its own validation (its full-suite safety evidence is the Set-level run under Cross-IPD validation, PR-501), and its spec amendment reconciled against its declared `- Scope-Paths:`.
- E-03 is satisfied by `56kip-yoh65` on disk in `.aw/records/plans/executed/` with `- Status: executed`, its diffs shown to change comment text only.
- [Owner: 70wuk-cag59 (record), 33zec-zus68 and 56kip-yoh65 (actions). Measured 2026-10-07, see Cross-IPD validation; nothing outstanding] THE SET-LEVEL CROSS-CHECK: every mechanism enumerated in Order 01's audit with a SIMPLIFY or DELETE disposition must be either acted on by Order 02 or Order 03, or carry a named carrier outside this Set. An audit row with a disposition and no actor is the one way this Set can complete while leaving its own stated work undone.

## Spec / documentation sync

- EXACTLY ONE SPEC IS AMENDED IN THIS SET, and not by this file. `33zec-zus68` declares spec `50wuq-buw14` in its own `- Scope-Paths:` and amends its constraints bullet, R6.2 and acceptance A16, because deleting the raising predicates contradicts A16 as literally written (F-5). That child states the reason in its own spec-sync section. It leaves R6.1 (one predicate per rule, no forking) UNTOUCHED, which it HONORS by re-homing the one consumed constant rather than duplicating it.
- NO OTHER SPEC IS TOUCHED BY ANY CHILD, and this is a measured claim rather than an assumption. Backlog `63faz-gir86` D8 already searched every `.spec.md` for the token, the location guess, the refusal code and the role vocabulary, and recorded that the per-run token and the location guess "are specified in NO spec" and that `50wuq-buw14` R4.5's honest-limit wording "already matches P15 and stays". Orders 01 and 03 each re-confirm the specs tree is unaffected in their own validation.
- GUIDING_PRINCIPLES.md IS NOT EDITED BY ANY CHILD. P15 already exists and already cites the design this Set implements; the Set APPLIES the principle rather than amending it. Stated because "update the principle" is a plausible misreading of a Set whose subject is that principle.
- NO CHANGELOG ENTRY FOR ANY CHILD. Order 01 adds a records document; Order 02 deletes symbols that F-2 shows are unreachable from any shipped path and preserves the one consumed token form byte-identically; Order 03 edits comments. No user-visible behavior changes anywhere in the Set.
- THE AUDIT RECORD IS THE SET'S DURABLE EXPLANATION, which is why it is Order 01 rather than a closing summary. A deletion or a reworded comment with no citable record of why invites the next author to revert it, and a diff is not a place to argue a principle.
- HISTORICAL RECORDS ARE LEFT ALONE BY EVERY CHILD. Executed plans `24waj-qug12` (created `wtiso_gate`), `25zuw-vic93` (implemented four of its bodies and asserted the stubs stay raising), `66moy-pap31` (the opt-in sandbox) and `42fuj-suf84` (the token) all describe the arrangements this Set changes. The plan contract forbids changing what an executed record records.

## Open questions

### OQ-01: Should the audit record be written before the remediation, as sequenced, or assembled from the children afterwards?

- Blocking: no
- Status: resolved
- Owner: reviewer
- Resolution or deferral rationale: RESOLVED AT REVIEW 2026-10-07 from on-disk history (D-1): the sequenced order WAS executed (`70wuk-cag59` record commit `d9564f8fb` precedes `33zec-zus68`'s `9f70eda69` and `56kip-yoh65`'s `bb0d7c7a1`), and the feared divergence did not occur: `33zec-zus68` deleted every body the audit marked DELETE (the whole of `wtiso_gate.py`), so record and tree agree. Original rationale follows. The Set sequences the record FIRST, and the reason is that both remediation children cite it by `<id6>` as the evidence for what they remove: a citation cannot point at a record that does not yet exist, and a deletion explained only by a commit message is the unexplained removal this Set exists to avoid. Order 01's caller census is also the Set's hard gate, which must run before Order 02 acts on it. Against that: writing the audit first means its DELETE rows predict what the children will do, and if Order 02 legitimately decides to keep a body (its own OQ-01), the record and the tree disagree until someone reconciles them. NOT BLOCKING because Order 02's V-03 requires it to RECORD its per-body decision and reason, so the divergence is captured where a reader will find it, and a research record's status and content can be amended without breaking an id6 citation (GUIDING_PRINCIPLES P5).
- Carrier-Declined: No carrier is owed under either answer. Both orderings are fully realizable with the three children as written, and neither leaves a deliverable unbuilt; only the sequence changes.

### OQ-02: Should this Set declare a dependency on backlog `63faz-gir86` landing first?

- Blocking: no
- Status: resolved
- Owner: reviewer
- Resolution or deferral rationale: RESOLVED AT REVIEW 2026-10-07 from on-disk evidence (D-2): no edge, as authored. `56kip-yoh65` executed BEFORE `63faz-gir86`'s `lifegate` children (its V-02 records `13sej-kiz72` at `approved`, not `executed`, and the token symbols present), reframed the F-1 comment without naming the token, and `785a687bd` then cited `56kip-yoh65` as carrier evidence in `90pez-tac26` and `13sej-kiz72`; so the either-order design held in practice. Original rationale follows. No child declares such an edge, deliberately. `63faz-gir86` carries `Blocks-Release: next` and deletes the driver token from `ipd_lifecycle`, a neighbourhood Order 03 also edits, so an edge would be defensible. It is refused because it would block a comment-only fix behind a much larger release-gating behavior change, and because Order 03's E-02 explicitly checks `63faz-gir86`'s landed state and reconciles in EITHER order, requiring its reframed wording to survive the token's later deletion without a second edit. The residual risk is an ordinary text collision in one neighbourhood of one file, which the runner's isolated-worktree and merge-revalidate path already handles. Against that: running after `63faz-gir86` would be simpler, since part of Order 03's target list may already be fixed and that child would shrink.
- Carrier-Declined: No carrier is owed under either answer. Order 03's E-02 handles both landed states inside the plan, so nothing is left unbuilt in either order, and its V-02 records which state was found.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [ ] V-01 validates E-01
  - Required evidence: `70wuk-cag59`'s path shown to be under `.aw/records/plans/executed/` with `- Status: executed`, and its own `V-01` through `V-05` shown to carry concrete pasted evidence rather than placeholders. Plus the audit record's `<id6>` and a pasted `aw find research <id6>` line confirming it is resolvable through the manifest, plus the `aw research index --check` lines naming that record. CORRECTED AT REVIEW 2026-10-07 (PR-502): `--check` exits 1 repository-wide on unrelated records (19 `stale-state-to-promote` findings measured), so a green `--check` is unsatisfiable and is not the bar; the bar is that no finding against the record other than `stale-state-to-promote` appears (measured: `86rob-qan26` carries exactly that one, because it is still `status: todo` while cited by executed plans, a curation step `aw research promote` performs and not a resolvability failure). Plus the explicit outcome of that child's hard gate: whether any product caller of any `wtiso_gate` predicate was found. If one was, E-02 must NOT be confirmed and the Set stops here.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: `33zec-zus68`'s path shown to be under `.aw/records/plans/executed/` with `- Status: executed`, and its own `V-01` through `V-06` shown to carry concrete pasted evidence. Plus the Set-level bare `python3 -m pytest` summary line recorded under Cross-IPD validation (CORRECTED AT REVIEW 2026-10-07, PR-501: the authored demand was that line "quoted from that child's record", which is unsatisfiable because `33zec-zus68`'s validation pastes only a targeted 4-test run and an executed record cannot be amended). Plus, quoted from that child's record: the BEFORE and AFTER rendered value of the preserved token form shown byte-identical, and the spec `50wuq-buw14` diff showing R6.1 unchanged. A child marked executed whose token form changed or whose spec amendment is absent does NOT satisfy this item.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: `56kip-yoh65`'s path shown to be under `.aw/records/plans/executed/` with `- Status: executed`, and its own `V-01` through `V-04` shown to carry concrete pasted evidence. Plus, quoted from that child's record: its classified census showing `runner_shared`'s baseline banner, `host_sandbox_profile`'s docstring and `attention_contract`'s `--by-human` note each classified DISCLAIMER and left untouched, and its demonstration that every genuine limitation survived the reframing. Plus the SET-LEVEL CROSS-CHECK: every SIMPLIFY or DELETE row in Order 01's audit is either acted on by Order 02 or Order 03 or carries a named carrier outside this Set; list any row that is not and name its carrier.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan is `to-review` and carries NO `- Readiness:` field, whose absence is deliberate: that field is
an output of `/plan-review` and writing it at authoring time would forge the attestation a gate reads.

This plan performs NO product change. It exists to sequence three children and to record why they are three
rather than one. An executor reaching this file directly should execute the children in Order (`70wuk-cag59`,
then `33zec-zus68`, then `56kip-yoh65`), respecting each child's declared `Item-Dependencies`, and then confirm each
`E-*` here from the child's state ON DISK rather than from memory of having run it. Under `aw oc run` or
`aw agy run` this plan is retired automatically once every child reads `executed`, spending no agent turn.

THE ONE WAY TO GET THIS SET WRONG is to treat the anti-malice vocabulary as the target. This repository's
honest-limit style NAMES a hostile agent deliberately, in order to state plainly that a mechanism does NOT
stop one, and F-3 measured that those disclaimers are where the vocabulary is densest. They are what P15
holds up as correct, and `runner_shared`'s baseline banner even forbids anyone to "improve" its load-bearing
sentence away. A child whose diff touches that banner, `host_sandbox_profile`'s docstring, or
`attention_contract`'s `--by-human` note has inverted the principle: it would delete the record of what this
repository does not defend against, which is the honest half of P15 and the more valuable one.

A SECOND WAY TO GET IT WRONG is to be helpful about the missing tests. Two test files this Set's subject code
cites do not exist, and the instinct is to write them. Do not. One was an AST caller census, which AGENTS.md
and GUIDING_PRINCIPLES P16 forbid outright and which the maintainer has ruled will not be restored; the other
proved a premise for a gate this Set is deleting on principle. Every child states what evidence replaces
them.

Backlog item `49hen-xon89` is this Set's origin (`- From-Backlog: 49hen-xon89`), and every child carries the same
field. That item carries NO `- Blocks-Release:` gate and none is invented here or in any child. The `chore`
classification is inherited and CONFIRMED by measurement rather than assumed: F-2 shows every symbol Order 02
deletes is unreachable from any shipped path, Order 01 adds a records document, and Order 03 edits comments,
so nothing a user perceives changes anywhere in the Set. The cost this closes falls on the next author who
meets a raising stub, a citation to a deleted test, or an anti-malice justification and takes any of them as
the house style.

---
id: 49rup-kix26
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/49rup-kix26.jsonl; use `aw show 49rup-kix26`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Make the two host drivers peers by re-homing the host-neutral half of the 47 oc-to-agy imports

## Concern

One host driver depends on the other host's driver module, so the two are not peers. RE-MEASURED BY AST WALK at HEAD `28e69e9d` (review, 2026-09-09): `agy_runipd.py` imports **48** names FROM `agent_workflows.oc_runipd` across eight `ImportFrom` statements (now at `:273`, `:315`, `:340`, `:1385`, `:2310`, `:2319`, `:2326`, `:2338`), while `oc_runipd` imports ZERO names from `agy_runipd`. Counted by AST rather than grep, so an `as <same-name>` re-export is counted once and a string mention is not counted at all.
THE FIGURE 47 IS STALE AND MUST NOT BE USED AS A CRITERION. This plan was authored at 48-minus-one: the 48th name is `dependency_status_detailed`, which is MISSING from every enumeration in this Set (the parent's F-9 groups, and child 01's E-02 group list, which itemizes exactly 47 and omits it). Verified by set difference: live-minus-enumerated is exactly `{dependency_status_detailed}` and enumerated-minus-live is EMPTY, so nothing else drifted. Every "47" in this Set is therefore an authoring-time snapshot, not a fact to assert. DERIVE THE COUNT BY AST AT EXECUTION TIME, and treat any hardcoded 47 or 48 as prose. This is not pedantry: V-02 originally required pasting "BEFORE (47)", which a correct measurement of 48 would fail.
THE COUNT HAS GROWN SINCE THE ITEM WAS FILED, WHICH IS THE ARGUMENT FOR DOING THIS NOW, AND IT GREW AGAIN DURING REVIEW. Backlog `34saw-rug18` recorded 40 on 2026-09-03; it was 47 at authoring on 2026-09-08 and 48 at review on 2026-09-09. Diffed against the item's list: `DriverError` and `build_isolation_notice` LEFT (the first because executed plan `46fix-faq80` moved it to `runner_shared`, verified by object identity across all three modules; the second because both hosts now define their own), and the arrivals are run-ordering, recovery-routing, earned-integration and tool-identity logic that is not opencode-specific at all. So the coupling is actively accreting at roughly one to one-and-a-half names per day, and the accretion outran this Set's own paperwork inside a single day, which is the strongest available argument for child 01's freeze guard.
MOST OF THE 47 ARE NOT OPENCODE-SPECIFIC. By name: dependency-graph evaluation (`edge_satisfied`, `dependency_status`, `dependency_depth`, `queue_sort_key`, `cascade_dependency_blocked`, `parse_dependency_token`, `preflight_dependency_findings`, `enforce_dependency_preflight`, `DEPENDENCY_FATAL_RULES`, `dependency_reasons`, `dependency_target_id6`, `_read_item_dependencies`, `_artifact_owners`), backlog closing (`BacklogCloseVerdict`, `close_backlog_item`, `commit_backlog_close`, `evaluate_backlog_close`, `process_backlog_close`, `resolve_backlog_item`, `record_unclosed_backlog_items`, `unclosed_backlog_items`, `render_unclosed_report`, `_read_from_backlog`, `CARRIER_KIND_IPD`, `CARRIER_KIND_OTHER`), shutdown reporting (`emit_shutdown_report`, `register_signal_report`, `signal_report_callback`), suite checking (`run_suite_check`, `SuiteCheckResult`), run ordering (`announce_run_order`, `run_order_rationale`, `simulate_dispatch_order`, `update_execution_order`), and recovery routing (`route_recovery_turn`, `classify_recovery_disposition`, `resolve_prior_lane`). None of those is about opencode.
THE ONE BEHAVIORAL DEFECT THIS LAYERING PRODUCED IS ALREADY FIXED, AND THAT MATTERS FOR THE GATE. The item's consequence 1 was `DriverError` existing as two distinct classes with a hand-written translation wrapper at `agy_runipd.py:87-93`, so `enforce_dependency_preflight` raised oc's class where agy's `main` caught agy's. VERIFIED FIXED at HEAD: `oc.DriverError is agy.DriverError is runner_shared.DriverError` -> `True`, and both drivers now bind it from `runner_shared` (`oc_runipd.py:176`, `agy_runipd.py:181`). Executed plan `46fix-faq80` did that, and its E-03 carried the release gate. So this Set is a LAYERING CORRECTION with no live behavioral defect of its own, which is exactly what the item's own gate paragraph says: "No `Blocks-Release` gate. This is a layering correction, not a live failure."

## Scope

The two children this correction needs. IN: (a) CLASSIFY every name in the AST-measured import set as host-neutral or genuinely opencode-specific, with the criterion stated and applied per name, and FREEZE the count so accretion becomes visible; (b) RE-HOME the host-neutral ones into `runner_shared.py` in reviewable batches, preserving the `as <same-name>` re-export form and keeping the oc-to-agy direction at zero. OUT: reconciling any DIVERGED symbol (`46fix-faq80` deferred those behind `lanectn` and its characterization baseline); changing any behavior whatsoever; adding a `Blocks-Release` gate this item deliberately does not carry.
THE SET SIZE IS "WHATEVER THE AST SAYS AT EXECUTION TIME", NOT A NUMBER FROM THIS PLAN. Stated in Scope because it changes what "all" means in child 01's obligation: the count was 40 at filing, 47 at authoring and 48 at review, so a child that classifies "the 47" and stops has left a name unclassified and child 02's residual check then cannot balance. Child 01 must classify the set it MEASURES, report the count it found, and note any delta against this Set's prose.

## Goal

Stop one host driver from being a library for the other, by moving the host-neutral names to the shared module and leaving only genuinely opencode-specific ones behind.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: drive the two children in order

- [ ] E-01 CONFIRM CHILD 01 (`14hew-qoz99`) IS EXECUTED before child 02 runs. The classification must be frozen before anything moves, because the item's own requirement is "Classify all 40 first ... Do not bulk-move". Read the child's `- Status:` on disk rather than trusting this table.
  ALSO CONFIRM THE CLASSIFICATION COVERS THE SET AS MEASURED AT ITS EXECUTION, not the 47 this Set's prose names. The count moved from 40 to 47 to 48 across six days, so a classification silently scoped to a stale list leaves a name unclassified and makes E-02's residual check unbalanceable. If child 01 reports a count differing from this plan's prose, that is CORRECT and expected; record the number it found.
  - Depends on: none
  - Expected outcome: `14hew-qoz99` reads `- Status: executed` and sits in `.aw/records/plans/executed/`; its classification covers every name in the AST-measured set at its own execution time, with the count it measured recorded.
  - Execution state: pending

- [ ] E-02 CONFIRM CHILD 02 (`14kiy-fip96`) IS EXECUTED and that the oc-to-agy import count is LOWER than it was, with the residual set being exactly the names child 01 classified as opencode-specific. A count that did not fall means nothing moved; a count that fell below the classification's prediction means something moved that was not sanctioned.
  COMPARE SETS, NOT NUMBERS, AND MEASURE BOTH ENDPOINTS YOURSELF. The BEFORE figure is whatever the AST reports when child 02 begins, not 47 and not 48; both appear in this Set's prose and both are snapshots. The load-bearing check is the SET DIFFERENCE against child 01's opencode-specific verdicts in both directions, which is immune to a drifting baseline in a way a count comparison is not. A name that ARRIVED between child 01 and child 02 will show up as an unexplained residual: that is a real finding to report, not a discrepancy to absorb.
  - Depends on: E-01
  - Expected outcome: `14kiy-fip96` reads `- Status: executed`; the residual oc-to-agy set equals child 01's opencode-specific set by two-way set difference, with any name that arrived mid-Set named explicitly rather than folded in; the agy-to-oc direction is still ZERO.
  - Execution state: pending

- [ ] E-03 CONFIRM BACKLOG `34saw-rug18` WAS CLOSED BY CHILD 02, not by this parent, and that no `Blocks-Release` gate was invented for it along the way. The item deliberately carries none.
  ITS CURRENT STATE IS `graduated`, NOT `open`, WHICH IS THE CORRECT STARTING POINT AND WAS UNSTATED. Verified at review: `.aw/records/backlog/graduated/20260903-runnerlayer-01-34saw-rug18-...backlog.md` reads `- Status: graduated` and carries NO `- Blocks-Release:`, so the transition child 02 performs is `graduated -> done` and no release gate can be inherited or need discharging. That also means the close is legitimate WITHOUT the HANDOFF/SATISFIED/DE-GATED ladder, which only fires for a gated item; do not go looking for an evidence citation the item does not require.
  THE SET HAS THREE PLANS, NOT FOUR. The grep this item and child 02's V-07 both prescribe was written as "all four plans in this Set"; there are exactly three (`49rup-kix26`, `14hew-qoz99`, `14kiy-fip96`), verified at review. Grep the Set as it exists rather than to a count, so a correct result is not read as a missing file.
  - Depends on: E-02
  - Expected outcome: backlog `34saw-rug18` reads `- Status: done`, transitioned from `graduated` by `14kiy-fip96` which carries `- From-Backlog: 34saw-rug18`; no plan in this Set (all THREE of them) carries a `- Blocks-Release:` field; `aw backlog check` clean.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

BOTH children are AUTHORED and `aw ipd lint` conforming, each `to-review`. There are NO placeholder rows: an orchestrator whose table declares a row resolving to no plan refuses retirement (`unauthored-child-rows`).

| Order | Id | What it does | Depends on |
|---|---|---|---|
| 01 | `14hew-qoz99` | Classify EVERY name in the AST-measured import set (47 when this Set was authored, 48 at review; derive it at execution time) as host-neutral or genuinely opencode-specific, with the criterion stated once and applied per name, and add a guard that FREEZES the count so future accretion fails a test instead of being discovered days later. Produces the classification as a reviewable artifact and moves nothing. | none |
| 02 | `14kiy-fip96` | Re-home the host-neutral names into `runner_shared.py` in reviewable batches, preserving the `as <same-name>` re-export form, keeping the admission rule (the shared module imports NEITHER runner), and extending the cross-driver symmetry test rather than replacing it. CLOSES backlog `34saw-rug18` (`graduated -> done`). | `executed:14hew-qoz99` |

BOTH CHILDREN WERE READ AT REVIEW AND THE TABLE MATCHES DISK, which is what makes this parent retirable rather than refused: `14hew-qoz99` is `Kind: child`, `Order: 1`, `Item-Dependencies: none`, `Status: to-review`; `14kiy-fip96` is `Kind: child`, `Order: 2`, `Item-Dependencies: executed:14hew-qoz99`, `Status: to-review`. Both pass `aw ipd lint --phase author` as conforming, both carry `From-Backlog: 34saw-rug18`, NEITHER carries a `Blocks-Release` field, and neither has a `Blocking: yes` open question (child 01 has two `Blocking: no`, child 02 three). So the declared rows both resolve and `find_unauthored_child_rows` has nothing to refuse on.

Hard constraints both children inherit, stated once here:

- THE oc-to-agy DIRECTION MAY ONLY SHRINK, AND THE agy-to-oc DIRECTION MUST STAY AT ZERO. Measured at review: 48 and 0 (it was 47 at authoring). No child may create a cycle, and `runner_shared` must import NEITHER runner, which is `46fix-faq80` E-01's already-established admission rule. Re-verified at review by AST walk over `runner_shared.py`: ZERO imports of either driver today, so the rule currently holds and a child breaks it only by adding one.
- THE `as <same-name>` RE-EXPORT FORM IS LOAD-BEARING, NOT COSMETIC. The item records that `ruff` REMOVED 6 of these re-exports on a first commit attempt, caught only by a cross-driver symmetry test. Confirmed at review that both `ruff` and `ruff-format` are pre-commit hooks here (`.pre-commit-config.yaml:45`, `:48`), so this will happen again unless the form is preserved deliberately.
- EXTEND THE SYMMETRY GUARD, NEVER REPLACE IT. `tests/test_runner_item_dependencies.py::CrossDriverSymmetryTests` asserts object identity via `test_the_implementation_is_shared_not_copied`. It is the test that caught the ruff deletion. Its `_SHARED_NAMES` tuple is where a re-homed name is registered. TWO CORRECTIONS FROM REVIEW: the tuple holds **TWELVE** names, not eleven as this Set says in three places (the twelfth is `dependency_status_detailed`, added by `79boq-raf31` E-04 precisely because its absence let the guard pass over agy's real copy, which is the exact failure mode this Set must not reintroduce); and the cited anchors have DRIFTED, the class now at `:1617` and the tuple at `:1633` rather than `:1179`/`:1182`. Find them by NAME.
- NO BEHAVIOR CHANGE WHATSOEVER. This Set moves definitions. If a move would change what any function does, what any exception `main` catches, or what any test asserts, STOP and report rather than adjusting the behavior to fit the move. `46fix-faq80` set this precedent: it re-parented one exception's base class and declared that as its ONE permitted exception, in writing.
- DO NOT TOUCH A DIVERGED SYMBOL. `46fix-faq80` deliberately deferred reconciling class (c) diverged symbols behind `lanectn` and its own characterization baseline, and named the two `PlanRecord` definitions as staying put. A name that is DEFINED DIFFERENTLY in the two drivers is not in this Set's scope; only names agy IMPORTS from oc are.
- NO CHILD ADDS A `Blocks-Release` GATE. The item deliberately carries none, and its one behavioral consequence was discharged by `46fix-faq80` E-03. If a child discovers a SECOND behavioral defect traceable to this layering, the item's own instruction is to "gate it then", which means filing it, not gating this Set retroactively.
- CHILDREN ARE SEQUENTIAL because the classification must be frozen before the move, NOT because of file overlap. The runner isolates each item in its own worktree and returns changes through the merge-and-revalidate gate, so overlap with the other Sets declaring `oc_runipd.py`/`agy_runipd.py` is not a runtime hazard and must not be reported to a human as one.

## Completion criteria (the whole Set is done only when)

- EVERY name in the AST-measured import set carries a recorded classification with a STATED criterion, so a later reader can re-derive the same answer (child 01). "Every" is measured at child 01's execution, not fixed at this Set's 47: the true count was 48 at review and had been 40 six days earlier.
- A guard FREEZES the oc-to-agy count, so the next name added to that import list fails a test rather than being discovered by an audit five days later (child 01).
- Every name classified host-neutral is DEFINED in `runner_shared.py` and resolves to ONE object from both drivers, asserted by object identity rather than grep (child 02).
- The residual oc-to-agy import set is EXACTLY the names classified opencode-specific, with no extras and no omissions (child 02).
- `runner_shared` imports NEITHER runner, and the agy-to-oc direction is still zero (child 02).
- No `as <same-name>` re-export was silently deleted by a formatter, demonstrated by a commit that passed the pre-commit hooks with the symmetry test green (child 02).
- No behavior changed: the full suite's failing NODE IDS are unchanged against a baseline measured in the executing worktree (both children).
- Backlog `34saw-rug18` is closed by child 02 and no `Blocks-Release` gate was invented (child 02).

WHICH V-ITEM OWNS EACH CRITERION, stated because a criterion no `V-*` demands evidence for is an aspiration rather than a gate. THIS PARENT'S V-ITEMS OWN ONLY ORCHESTRATION: that each child reached `executed` in order, that the count fell to exactly the predicted residual, and that the backlog ledger was discharged by child 02. EVERY SUBSTANTIVE CRITERION is owned by a child's own `V-*`, where the pre-transition E/V checkpoint is enforced. This parent does NOT re-verify any of them; citing a child's pasted evidence is the correct discharge.

## Cross-IPD validation

- CID-1: THE DIRECTION IS MONOTONE. The AST-measured count of names `agy_runipd` imports from `oc_runipd` is strictly LOWER after this Set than the count measured at child 02's own start; the count `oc_runipd` imports from `agy_runipd` is 0 before and 0 after. Measured by AST walk over `ImportFrom` nodes, never by grep. DO NOT PIN THE BEFORE FIGURE TO A LITERAL: it was 40 at filing, 47 at authoring and 48 at review, so a hardcoded baseline would fail a correct run. Measure both endpoints in the executing worktree and paste both.
- CID-2: NO CYCLE. `runner_shared` imports neither `oc_runipd` nor `agy_runipd`, asserted by AST rather than by import success (a lazy in-function import succeeds at module load and is still a layering violation).
- CID-3: RESIDUAL EQUALS CLASSIFICATION. The set of names still imported oc-to-agy after child 02 is exactly the set child 01 classified opencode-specific. A set difference in EITHER direction is a failed CID-3, printed as two empty sets rather than asserted in prose.
- CID-4: IDENTITY, NOT TEXT. Every re-homed name resolves to the SAME object from `oc_runipd`, `agy_runipd` and `runner_shared`. Grep cannot distinguish a shared object from a textually identical copy, which is how `render_stream` was re-forked.
- CID-5: NO BEHAVIOR CHANGE. The bare suite's failing NODE IDS are identical before and after the Set, against a baseline measured in the executing worktree. Totals are not evidence; node ids are.
- CID-6: THE FORMATTER DID NOT WIN. A commit made through the repository's own pre-commit hooks left every `as <same-name>` re-export intact, demonstrated by the symmetry test passing AFTER that commit rather than only in the working tree.

## Project conventions discovered (Step 0)

- AN ORCHESTRATOR HOLDS ORCHESTRATION, NOT WORK OF ITS OWN. This parent's three items each CONFIRM a child's terminal state or the ledger; no classification, no move, and no measurement of its own lives here. VERIFIED AT REVIEW IN THE CODE, not taken from guidance: `ipd_lifecycle.ROLLUP_OMITTED_GATES` names exactly one omission, `pre-transition-ev-checkpoint`, and its recorded reason is that under `aw run` "an orchestrator's items are performed by NOBODY (the runner supersedes its coordination role), so the requirement is unsatisfiable by construction". Every other gate in `ROLLUP_SHARED_GATES` (worker-role refusal, actor-and-message, early crash recovery, the exclusive finalize lock, and more) still runs. CONSEQUENCE FOR THIS PARENT: its three E-items will NEVER be performed or verified under a runner, so they are legitimate ONLY because each is a pure confirmation whose substance a child's own `V-*` already gates. Do not add an item here that produces anything.
- RETIREMENT IS GATED ON THE CHILD TABLE RESOLVING. `runner_shared.find_unauthored_child_rows` refuses when a DECLARED row resolves to no plan, and is deliberately one-directional (extra children on disk are fine). Both declared rows resolve, so this parent is retirable. A non-numeric token like `03+` would refuse forever; this table uses `01` and `02`, so it is safe.
- `46fix-faq80` IS THE PRECEDENT AND THE PRECONDITION. It created `runner_shared.py`, moved 34 common symbols as a PURE MOVE verified by AST-identity plus object-identity assertions, declared its ONE permitted behavior change in writing, and explicitly fenced out "re-homing the 40 oc-to-agy imports". It reads `- Status: executed`. Read it before designing either child.
- THE MODULE NAME WAS DECIDED. `46fix-faq80` OQ-01 resolved `runner_common` -> `runner_shared` by maintainer ruling, because the latter "reads as the module shared by the host runners, whereas `runner_common` can be misread as a generic dumping ground". The item still says `runner_common`; the real module is `runner_shared.py`.
- `ruff` WILL DELETE AN UNUSED RE-EXPORT. Both `ruff` and `ruff-format` are pre-commit hooks here. The `as <same-name>` form is what makes a re-export survive, and the repository documents the previous loss of six of them.
- THE SYMMETRY TEST IS THE REAL GUARD. `tests/test_runner_item_dependencies.py::CrossDriverSymmetryTests` (`:1179`) checks presence AND object identity for eleven of these names, and separately asserts a shared module "must not learn about the runner or its run state". Extend it.
- Suite bare: `python3 -m pytest`. Measure the baseline in the executing worktree and compare failing NODE IDS, never totals. RE-MEASURED AT REVIEW at HEAD `28e69e9d`: `1 failed, 5919 passed, 3 skipped, 2 xfailed`, and the failure is `tests/test_reporting_contract.py::ParityTests::test_only_expected_files_contain_the_full_contract_prose` (ENVIRONMENTAL, from a gitignored local `opencode-recovery/` dump). BOTH HALVES of this Set's stated baseline were stale: it says `1 failed, 5648 passed` attributed to `tests/test_orchestrator_retirement.py`, which now gives `112 passed`. Measure your own and quote neither figure.
- THE MODULE NAME `runner_common` SURVIVES IN THIS SET'S OWN PROSE, which F-8 flags for the backlog item but which this parent then repeated in its own child table ("keeping `runner_common`-style admission"). Corrected at review. The module is `runner_shared.py`; there is no `runner_common.py`.

## Findings

| Id | Severity | Location (measured at HEAD `44d4950d`) | Finding | Evidence |
| --- | --- | --- | --- | --- |
| F-1 | HIGH | `agy_runipd.py:266`, `:308`, `:333`, `:1399`, `:2371`, `:2380`, `:2387`, `:2399` | `agy_runipd` imports 47 names from `oc_runipd` across EIGHT statements; `oc_runipd` imports 0 from agy. The item recorded 40 across six. | AST walk over `ImportFrom` nodes in both modules |
| F-2 | HIGH | measured | THE COUPLING IS ACCRETING at roughly 1.4 names per day. Diffed against the item's list: `DriverError` and `build_isolation_notice` left; `_read_kind`, `announce_run_order`, `build_verify_and_continue_notice`, `classify_recovery_disposition`, `resolve_prior_lane`, `route_recovery_turn`, `run_order_rationale`, `simulate_dispatch_order`, `update_execution_order` arrived. | set difference between the item's 40 and the live 47 |
| F-3 | DISCHARGED | `oc_runipd.py:176`, `agy_runipd.py:181`, `runner_shared.py:159` | The item's ONE behavioral consequence is FIXED: `oc.DriverError is agy.DriverError is runner_shared.DriverError` -> `True`, both bound from `runner_shared`. `46fix-faq80` E-03 did it and carried the release gate. So this Set has no live behavioral defect, which is why it carries no gate. | identity check; source read |
| F-4 | STALE-CITATION | `agy_runipd.py:84-96` | The item cites a hand-written `DriverError` translation wrapper at `agy_runipd.py:87-93`. That code is GONE; the range now holds a `render_stream` re-export comment. An executor navigating by the item's line numbers reads the wrong code. | source read |
| F-5 | HIGH | pre-commit config; item consequence 2 | `ruff` and `ruff-format` are both pre-commit hooks, and `ruff` previously REMOVED 6 of these re-exports on a first commit attempt, caught only by a cross-driver symmetry test. The `as <same-name>` form is load-bearing. | `.pre-commit-config.yaml`; the item's recorded incident |
| F-6 | MED | `tests/test_runner_item_dependencies.py:1179`, `:1182` | `CrossDriverSymmetryTests` asserts presence and OBJECT IDENTITY for eleven of these names and separately forbids a shared module learning about run state. This is the guard to extend. | source read |
| F-7 | MED | `.aw/records/plans/executed/20260903-rununify-02-46fix-faq80-...ipd.md` | THE SEQUENCING PRECONDITION IS SATISFIED: `46fix-faq80` is `executed` and its scope fence says "Do NOT re-home the 40 oc-to-agy imports", so the work is real and unowned. | that plan's `- Status:` and fence text |
| F-8 | MED | `46fix-faq80` OQ-01 | The module is `runner_shared.py`, not `runner_common.py` as the item says; the rename was a maintainer ruling with a stated reason. | that plan's resolved OQ |
| F-9 | LOW | measured | Most of the set is plainly host-neutral by name: 13 dependency-graph, 12 backlog-closing, 4 run-ordering, 3 recovery-routing, 3 shutdown-reporting, 2 suite-checking, and a remainder covering the nested-`aw` pin, tool identity and earned-integration. So the classification is expected to move most of the list, and a classification that keeps most names in oc would be the surprising result worth explaining. | grouped the live set by concern |
| F-10 | HIGH | measured at review, HEAD `28e69e9d` | THE COUNT IS 48, NOT 47, AND 47 WAS USED AS A PASS CRITERION. AST walk gives 48 names across the same eight statements. The 48th is `dependency_status_detailed`, and it is ABSENT from every enumeration in this Set: the parent's F-9 groups and child 01's E-02 group list, which itemizes exactly 47. Verified by two-way set difference: live-minus-enumerated is exactly `{dependency_status_detailed}`, enumerated-minus-live is EMPTY, so nothing else drifted. V-02 originally demanded pasting "BEFORE (47)", which a correct measurement would fail. The count also moved DURING this Set's own review (47 -> 48 in one day), which is itself the argument for child 01's freeze guard. | AST walk; set difference against both plans' enumerations |
| F-11 | MED | `tests/test_runner_item_dependencies.py:1617`, `:1633` | THE SYMMETRY GUARD HOLDS TWELVE NAMES, NOT ELEVEN, and this Set says eleven in three places. The twelfth is `dependency_status_detailed`, added by `79boq-raf31` E-04 because its absence let the guard pass over agy's real copy, which is precisely the failure this Set must not reintroduce. The cited anchors also drifted: the class is at `:1617` and the tuple at `:1633`, not `:1179`/`:1182`. | read the tuple; counted it in-process |
| F-12 | MED | `.aw/records/backlog/graduated/...34saw-rug18...backlog.md` | BACKLOG `34saw-rug18` IS ALREADY `graduated`, WHICH THIS SET NEVER STATES. So child 02's close is a `graduated -> done` transition, not a close from `open`, and since the item carries NO `Blocks-Release` the close needs no HANDOFF/SATISFIED/DE-GATED evidence at all. Worth stating so an executor does not hunt for a gate discharge the item does not require. | read the item's `- Status:` and gate fields |
| F-13 | LOW | this Set's own prose | THE SET HAS THREE PLANS, NOT FOUR. Both this parent's V-03 and child 02's V-07 prescribe a grep over "all four plans in this Set"; there are exactly three (`49rup-kix26`, `14hew-qoz99`, `14kiy-fip96`). A conscientious executor could read a correct three-file result as a missing file. | counted the Set on disk |
| F-14 | LOW | this parent's child table | THIS PARENT REPEATS THE `runner_common` ERROR ITS OWN F-8 FLAGS. F-8 correctly records that the module is `runner_shared.py` and the item's `runner_common` is stale, and then the child table says "keeping `runner_common`-style admission". Corrected. | read both passages |

## Proposed changes (ordered, validatable)

1. Child 01 (`14hew-qoz99`) classifies all 47 names against a stated criterion and freezes the count with a guard, moving nothing.
2. Child 02 (`14kiy-fip96`) re-homes the host-neutral ones into `runner_shared.py` in reviewable batches, preserving re-export form, keeping the shared module free of runner imports, and extending the symmetry guard. It closes backlog `34saw-rug18`.

## Deferred / out of scope (with reason)

- RECONCILING ANY DIVERGED SYMBOL. `46fix-faq80` deliberately deferred class (c) diverged symbols behind `lanectn` and its own characterization baseline, and named the two `PlanRecord` definitions as staying. This Set moves only names agy IMPORTS from oc; a name defined differently in both is a different problem.
- ANY BEHAVIOR CHANGE. Named in the fence because a move that "tidies" a body while relocating it is the most likely way this Set breaks something. `46fix-faq80` set the precedent of declaring its single permitted exception in writing.
- ADDING A `Blocks-Release` GATE. The item explicitly carries none and explains why. If a second behavioral defect is traced to this layering, the item's instruction is to gate it then, which means filing a new item.
- THE REVERSE DIRECTION. `oc_runipd` imports zero names from agy and this Set must keep it there. Nothing to do, stated so a reader does not look for it.
- SPLITTING `oc_runipd.py` OR `agy_runipd.py` GENERALLY. The `rununify` Set (`25fuk-xir76`, approved, with unauthored children 03+) owns the broader unification. This Set does the ONE thing that Set explicitly fenced out.

## Scope check

- Over-scope: none. This parent edits no source file; its `Scope-Paths` are the two children it authored.
- Under-scope: stated rather than left as `none`. After this Set the drivers are peers with respect to IMPORTS, but they still each carry their own diverged symbols and their own `SUCCESS_STATES`-style duplicated constants (measured equal but not identical), which `rununify` owns.

## Required tests / validation

Each child carries its own tests. This parent runs none: its three items read child status and the ledger from disk. `python3 -m pytest` bare is each child's obligation, with the baseline measured in the executing worktree and failing NODE IDS compared, never totals. CID-5 makes an unchanged failing-node-id set the Set's central evidence, since this is a pure-move Set.

## Spec / documentation sync

N/A for this parent, with the reason stated rather than asserted: this Set relocates definitions and changes no documented contract, no operator-facing string, and no run-record shape. No spec governs which module a host-neutral helper lives in.
ONE THING FOR CHILD 02 TO CHECK RATHER THAN ASSUME: if any re-homed name is NAMED in a spec, a README, or a docstring that cites its module path, that citation becomes wrong when the definition moves. Grep the `.aw/records/specs/` tree and the package docstrings for the re-homed names before finalizing, and fix any stale module-path citation as documentation rather than leaving the tree self-contradictory. Do NOT edit spec `76hik-sih74`'s §4.2 finding-code table under any circumstances: it is transcribed verbatim into `run_evidence.RUN_FINDING_CODES` with a byte-equality test, so editing a cell IS a code change.

## Open questions

### OQ-01: What is the criterion for host-neutral, and who arbitrates a genuinely ambiguous name?

- Blocking: no
- Status: open
- Owner: child 01 (`14hew-qoz99`) executor, escalating to the maintainer only for names the criterion cannot settle
- Resolution or deferral rationale: NOT blocking this parent, which performs no work; it is child 01's first task and is recorded there as that child's own OQ (child 01 carries it as its own OQ-01, verified at review, so the delegation is real and not a dangling hand-off). It stays OPEN here deliberately rather than being resolved by review: the criterion's APPLICATION to individual names is the deliverable child 01 exists to produce, and a reviewer choosing verdicts in advance would pre-empt the artifact the Set is built to review. What review CAN settle, and does: the criterion itself is sound and should be adopted as stated, namely that a name is opencode-specific only if its BODY references an opencode-only concept (the `opencode` binary, its CLI flags, its session format), because it is the only formulation offered that is checkable from the code rather than from a name's connotations. The plan's three worked examples were spot-checked and hold: `announce_run_order` is plainly neutral; `run_suite_check` is the genuinely arguable one; and `pinned_child_env`/`pinned_module_argv` are documented in-tree as needing to stay symmetric across both drivers, so they are neutral by their own comment despite sounding host-specific. Child 01 must state the criterion it used, list any name the criterion could not settle, and escalate only those. One addition from review: `dependency_status_detailed` must appear in that classification, since every enumeration in this Set omitted it (F-10).

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [ ] V-01 validates E-01
  - Required evidence: paste child `14hew-qoz99`'s `- Status:` line and its path, read at validation time, showing `executed` and `.aw/records/plans/executed/`. Paste the classification it produced (EVERY name in the set it measured, with verdicts) and the criterion it stated, since that artifact is what child 02 is reviewed against. STATE THE COUNT IT MEASURED and, if it differs from this Set's prose (47, or 48 as re-measured at review), confirm the classification covers the LARGER set: a classification of 47 names when 48 are imported leaves one unclassified and makes V-02's set difference unbalanceable. Confirm `dependency_status_detailed` specifically carries a verdict, since it is the name every enumeration in this Set omitted.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste child `14kiy-fip96`'s `- Status:` line and path showing `executed`. Paste the AST-measured oc-to-agy import count BEFORE and AFTER as MEASURED IN THE EXECUTING WORKTREE, and the agy-to-oc count both times (0 and 0). Do NOT assert a literal BEFORE figure: this Set's prose carries both 47 and 48 and the true value moved during review, so a hardcoded baseline would fail a correct run. The load-bearing evidence is the SET DIFFERENCE between the residual imports and child 01's opencode-specific classification, printed as two empty sets; a nonempty difference in either direction is a failed V-02, EXCEPT that a name which arrived between the two children must be named explicitly as such rather than silently absorbed. Paste the AST assertion that `runner_shared` imports neither runner.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste backlog `34saw-rug18`'s `- Status:` line showing `done`, and name WHICH child closed it, confirming this parent closed none. Note its prior state was `graduated` (verified at review), so the expected transition is `graduated -> done`. Paste `aw backlog check` clean. Paste a grep over ALL THREE plans in this Set (`49rup-kix26`, `14hew-qoz99`, `14kiy-fip96`; there are three, not the four this item previously said) showing NO `- Blocks-Release:` field was added, since the item deliberately carries none and inventing one would be a false gate. Confirm no gate-discharge evidence was fabricated: the item carries no gate, so none is owed.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract: this parent commits nothing and edits no source file. Each child commits ONLY the files it changed, path-scoped (`git commit -m msg -- <paths>`); never `git add -A`, never `-a`, never push. Verify the staged set with `git diff --cached --name-only` before every commit and RE-VERIFY after any failed or hook-interrupted commit, since `pre-commit` can restore another agent's paths into the index, and since this Set's commits will be hook-rejected at least once if a formatter strips a re-export. Paste ACTUAL runner output when reporting tests passed.

Post-gate lifecycle: requires explicit human approval (`aw ipd set approved 49rup-kix26 --by-human --message ...`) before execution. Do NOT hand-write a `Readiness:` field. The runner retires this orchestrator automatically once both children read `executed` on disk; if a human executes the Set by hand instead, work the three E-items above in order.

WHAT RETIREMENT ACTUALLY OMITS, verified in the code at review so nobody has to infer it: `ipd_lifecycle.ROLLUP_OMITTED_GATES` names exactly ONE omission, the `pre-transition` E/V checkpoint, on the recorded ground that an orchestrator's items are "performed by NOBODY" under a runner. Every other gate still runs, including the worker-role refusal, actor-and-message, early crash recovery and the exclusive finalize lock. Two consequences for whoever reads this parent. FIRST, its three E-items are legitimate ONLY because each merely CONFIRMS a fact a child's own `V-*` already gated; do not add an item here that produces a deliverable, establishes a baseline, or reconciles records, because it would be marked complete having never been performed. SECOND, retirement is refused if a DECLARED child row resolves to no plan; both rows resolve today (checked at review), so no refusal is expected, and a refusal would signal that a child was renamed or removed rather than that anything is wrong with this file.

MEASURE, DO NOT QUOTE. Every count in this plan is a snapshot: the import set was 40 at filing, 47 at authoring, 48 at review; the symmetry tuple holds 12 names, not 11; the Set has 3 plans, not 4; and the suite baseline was stale in both halves. Re-derive each by AST or by reading the file at execution time, and re-locate `CrossDriverSymmetryTests`, `_SHARED_NAMES` and every driver anchor by NAME rather than by any line number written here.

---
id: 28hes-wot14
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/28hes-wot14.jsonl; use `aw show 28hes-wot14`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Refuse a Kind: child at Order 0 in aw group and aw rename by consulting the schema rule at the write site

## Concern

TWO MUTATING VERBS WILL WRITE A STATE THE SCHEMA FORBIDS, AND A THIRD VERB ALREADY REFUSES THE SAME STATE. `ipd_schema.validate_metadata` rules that a `Kind: child` plan may not sit at Order 0 (`MetaError("Order", "child Order must be an integer >= 1")`), `ipd_lint.check_metadata` surfaces that as `IPD-M104`, and `ipd_authoring.run_scaffold` CONSULTS the rule at its own write site (`if kind == S.KIND_CHILD and order < 1: print("error: child Order must be >= 1"); return 2`). `plans_refs.run_set_assign` (`aw group plans`) and `plans_refs.run_mv` (`aw rename plans`) do not consult it at all, so the same repository disagrees with itself about whether the state is writable depending on which verb you reach for.
RE-REPRODUCED AT THIS HEAD `62871f64`, IN THROWAWAY REPOS, DRIVING THE REAL CLI WITH `PYTHONPATH` PINNED TO THIS LANE, not inferred from the backlog item and not taken on `23tub-baq26`'s word. The pin matters: `40fev-yan31` records that the editable install resolves to the MAIN checkout, so a bare `-m agent_workflows` from a lane tests the wrong source. Four measurements. (1) `aw group plans bbb222 --set newset --order 0 --rename --apply` on a seeded `Kind: child` at Order 1 printed `renamed ... 20260920-probeset-01-bbb222-probe-child-one.ipd.md -> ... 20260920-newset-00-bbb222-probe-child-one.ipd.md`, exit 0, no warning, leaving `- Order: 0` in the front matter; `aw ipd lint` on the result then exits 1 with `! IPD-M104: Order: child Order must be an integer >= 1`. (2) THE METADATA-ONLY PATH DOES IT TOO, and worse: `aw group plans ddd444 --set metaset --order 0 --apply` (no `--rename`) wrote `- Order: 0` while the filename kept `-03-`, so the file contradicts its own name. (3) `aw rename plans ccc333 --order 0 --apply` DOES THE SAME THING, which the backlog item does not mention: it renamed `20260920-probeset-02-ccc333-...` to `20260920-probeset-00-ccc333-...` and wrote `- Order: 0`, exit 0. So the item's title ("aw group/rename") is right and its body, which reasons only about `group`, is incomplete: `run_mv` is the verb `23tub-baq26` held up as ALREADY CORRECT for Order PRESERVATION, and it is equally unguarded for Order VALIDITY. Those are two different properties and only the first was fixed. (4) `aw ipd scaffold --kind child --set sc --order 0` refuses with `error: child Order must be >= 1`, exit 2, file not written. Same rule, same repository, opposite answer.
THE BACKLOG ITEM'S THIRD REASON FOR NOT BUILDING IS THE ONE THAT SURVIVES AND IT IS AN IMPLEMENTATION CONSTRAINT, NOT AN OBJECTION. It says the refusal "MUST be conditional on `- Kind: child`, because an ORCHESTRATOR at Order 0 is correct and common. That conditionality is cheap to state and easy to get wrong." Measured, and the risk is larger than stated in two ways the item does not name. FIRST, THE MULTI-PLAN CASE LEGITIMATELY USES `--order 0`: `aw group plans ggg777 eee555 fff666 --set asmset --order 0 --rename --apply` with the ORCHESTRATOR named first correctly produced `-00-` for the orchestrator and `-01-`/`-02-` for the two children, exit 0, every plan valid. That is the documented way a Set is assembled, so a refusal that fires on the FLAG VALUE rather than on each plan's RESOLVED order would break working behavior. The refusal must be evaluated PER PLAN, after `order = start_order + i`. SECOND, 102 PLANS IN THIS TREE CARRY NO `- Kind:` LINE AT ALL (100 in `executed/`, 2 in `not-executed/`), and `ipd_schema.validate_metadata` reads `kind = fields.get("Kind")` with NO default, so a `Kind`-less plan at Order 0 gets NO `IPD-M104` (measured: a seeded `Kind`-less plan regrouped to Order 0 lints with exit 1 but no `M104`). A refusal keying on `Kind: child` is therefore correctly SILENT on all 102, and it must not key on the absence of the field.
THE SECOND REASON HAS A DEAD PREMISE, checked rather than inherited. The item argues a refusal is risky because "`aw group ... --set <new>` is the RECOMMENDED RECOVERY for a setid collision (spec 77sin-div76 I4)". Spec `77sin-div76` is `Status: superseded`, retired 2026-09-10 and SUPERSEDED BY `53kus-woy60`, whose own history entry records that the maintainer REVERSED the central invariant: a setid is a shared cross-type topic label, so the collision the recovery recovered FROM is now the specified behavior. The recovery path still exists for the surviving within-type case (`53kus-woy60`: "The rule keeps its recovery command for the surviving case"), so the concern is not zero, but it is much narrower than the item states: a within-type setid repair uses `--set`, and a repair that passes NO `--order` cannot trip this refusal at all, because `23tub-baq26` made an absent flag PRESERVE each plan's own Order. The refusal can only ever fire on an EXPLICIT `--order 0`.
THE FIRST REASON IS CORRECT AND IT IS WHY THIS IS `low` PRIORITY, NOT WHY IT SHOULD NOT BE BUILT. `23tub-baq26` closed the accidental path, so the remaining surface is an explicit `--order 0` typed at a child, which is rare. What makes it worth closing anyway is the SWEEP'S VERDICT, which has changed since the item was filed and is the strongest new fact here. The item says "with a child at Order 0 on disk, `aw ipd lint` exits 1 on IPD-M104 while `aw check plans` and bare `aw check` both exit 0, so nothing in a repo-wide sweep reports it (the reachability half of that is 54vor-paz95's subject)". `54vor-paz95` HAS SINCE EXECUTED. Measured now: `aw check plans` DOES report the diagnostic, as `check.ipd-lint-diagnostic` carrying `IPD-M104 Order: child Order must be an integer >= 1` in its detail. But it reports it at `"severity": "info"`, the run prints `✓ CONFORMS 2 plans checked`, and it EXITS 0. So the state is now visible and still not gating, which means the sweep will not stop it and the only surface that refuses it is the per-file verb an operator has no reason to run after a successful regroup.

## Scope

Make `aw group plans` and `aw rename plans` REFUSE (exit 2, nothing written) when a named plan's own front matter says `- Kind: child` AND its RESOLVED Order is 0, naming the plan, the rule, and the override in the message; add a `--allow-invalid-order` escape hatch so a deliberate act is still possible; declare that flag in `command_surface.py` so the declared surface cannot drift from the parser; and pin the permitted cases (orchestrator at 0, `Kind`-less plan at 0, multi-plan `--order 0` with an orchestrator first, bare regroup with no `--order`) with tests. The refusal consults `ipd_schema`'s existing rule rather than re-spelling the comparison. EXCLUDES: changing the rule itself or its message text in `ipd_schema`/`ipd_lint`; changing `IPD-M104`'s severity in `aw check` (a separate policy question, deferred); `research_refs.run_set_assign` and `artifact_rename.run_group_generic` (other trees, other grammars, no `Kind` field); the `aw group research` Order-preservation defect (`92koq-jus11` owns it); the `aw group plans` date fallback (`26kec-mix28` owns it); sweeping or repairing any existing plan; and the orchestrator-at-nonzero mirror case, which is measured here and deferred with a filing obligation.

## Goal

Stop two mutating verbs from writing a plan state a third verb already refuses and the schema already forbids, by consulting the existing `ipd_schema` rule at the write site instead of leaving it to a per-file lint an operator has no reason to run.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: pin the gap and the cases that must keep working

- [x] E-01 REPRODUCE THE GAP AS FAILING TESTS FIRST, AND PIN THE PERMITTED CASES IN THE SAME PASS, so the refusal in E-02 cannot pass by refusing too much. Write them in `tests/test_group_verb_policy.py`, which already drives `aw group` for every backend in a temp git repo.
  DO NOT REUSE THAT FILE'S `_run_group` HELPER. Measured: it hardcodes the selector `zzzzzz`, passes no `--apply`, accepts no `--order`, and no test in the file has ever seeded a plan. It cannot express any test this plan needs. Write a new helper that seeds a plan file and drives the real CLI, and follow `92koq-jus11`'s recorded lesson (its PR-901) rather than rediscovering it.
  PIN `PYTHONPATH` IF YOU SHELL OUT. `40fev-yan31` records that the editable install names an absolute path to the MAIN checkout, so a `-m agent_workflows` subprocess from a lane imports the MAIN tree: a test can PASS while the tree under test is unfixed. The existing helper avoids this by calling `cli.main` in-process with `redirect_stdout`; prefer that, and if you must subprocess, pin `PYTHONPATH` to the tree under test.
  THE TWO MUST-FAIL CASES: `aw group plans <child> --set X --order 0 --rename --apply` and `aw rename plans <child> --order 0 --apply`, each on a seeded `- Kind: child` plan. Both exit 0 at HEAD and write `- Order: 0`; both must exit 2 and write nothing after E-02/E-03.
  THE FOUR MUST-NOT-BREAK CASES, each measured working at HEAD and each a way a careless refusal breaks the common case: an ORCHESTRATOR regrouped with `--order 0`; a plan carrying NO `- Kind:` line regrouped with `--order 0` (102 plans in this tree are in that state and the schema emits no `IPD-M104` for them; the 102 re-measured identical at review, while the total moved 950 -> 1033 in a day, so do not pin the ratio); a MULTI-PLAN `--order 0` naming the orchestrator FIRST, which correctly yields `-00-`/`-01-`/`-02-`; and a BARE regroup with no `--order` at all, which `23tub-baq26` made preserve each plan's own Order.
  - Depends on: none
  - Expected outcome: two tests failing at HEAD (one per verb) and four passing guard tests, all six in one file, with the failing-first output captured before E-02 is written.
  - Execution state: performed

### Task group 2: consult the rule at the write site

- [x] E-02 REFUSE IN `aw group plans` WHEN A NAMED PLAN IS A `Kind: child` AND ITS RESOLVED ORDER IS 0, evaluated PER PLAN and not on the flag. The resolution happens in `plans_refs.plan_set_assign`, where `order` is computed as `(start_order + i) if start_order is not None else _preserved_order(src.name, text)` ABOVE the `if rename:` split, so ONE check placed there covers BOTH the clustering branch and the metadata-only branch that `23tub-baq26`'s F-11 showed is the worse of the two.
  PER PLAN IS THE WHOLE POINT. A refusal keyed on `start_order == 0` would break the measured-legitimate `aw group plans <orch> <child> <child> --set X --order 0 --rename --apply`, which correctly assigns `-00-` to the orchestrator and `-01-`/`-02-` to the children. Only the plan whose OWN resolved order is 0 while its OWN front matter says `Kind: child` may be refused.
  READ `- Kind:` FROM THE PLAN'S OWN TEXT AND REQUIRE IT TO BE PRESENT AND EQUAL TO `child`. `plan_set_assign` already holds `text = src.read_text(...)`, so no extra read is needed. A missing field must NOT refuse: `ipd_schema.validate_metadata` does `kind = fields.get("Kind")` with no default and emits no `IPD-M104` for a `Kind`-less plan, and 102 plans here carry no such line. Use a shared reader rather than a new regex: `runner_shared._read_kind` exists for exactly this ("the RELIABLE signal for 'is this an orchestrator' - NOT the Order number") and returns None when absent.
  DO NOT RE-SPELL THE COMPARISON; CALL `ipd_schema.validate_metadata` WITH A MINIMAL FIELD MAP carrying the plan's own `Kind` and the RESOLVED Order, and look for an `Order` `MetaError`. OQ-02 resolves this by measurement rather than leaving it open, and the measured behavior is exactly what this item needs: `Kind: child` at `Order: 0` yields `[('Order', 'child Order must be an integer >= 1')]`, `Kind: orchestrator` at `0` yields `[]`, and a map with NO `Kind` key at `0` yields `[]`, which is the silence F-05 requires. FILTER ON `e.field == "Order"`: `validate_metadata` also reports unrelated missing required fields, so an executor testing the truthiness of the whole list would refuse every plan.
  `ipd_authoring.run_scaffold` currently RE-SPELLS the rule (`if kind == S.KIND_CHILD and order < 1: print("error: child Order must be >= 1")`) against `ipd_schema`'s own "child Order must be an integer >= 1", and those two strings have already diverged; do not add a third. `tests/test_ipd_schema.py` pins the schema's exact message text, so changing THAT string is out of scope.
  REFUSE BEFORE ANYTHING IS WRITTEN, with exit 2. `run_set_assign` already returns `MutationResult(2)` for its other refusals (empty selector, setid too long, `plan_set_assign` error), so this must return the same shape and reach `apply_renames` never. Do not change the `MutationResult` contract: the noun-verb router consumes it to place the self-commit offer ONCE at the dispatch site.
  REFUSE IN PREVIEW TOO. A preview that reports `--- would rename ... -> ...-00-...---` and exits 0 for a mutation the apply now refuses is a false advertisement of the same class `23tub-baq26` fixed in `apply_renames`'s preview. The check sits in `plan_set_assign`, which runs before the `apply` branch, so this is automatic; assert it rather than assuming it.
  NAME THE PLAN, THE RULE, AND THE OVERRIDE IN THE MESSAGE, which is the backlog item's own third acceptance criterion ("name the plan and the rule in the refusal message so an operator can pass a deliberate override or fix the Order"). An operator with three plans named cannot act on "a child may not be at Order 0" alone.
  - Depends on: E-01
  - Expected outcome: `aw group plans` exits 2 and writes nothing when a named `Kind: child` resolves to Order 0, on both branches and in preview; the orchestrator, `Kind`-less, multi-plan and bare cases still succeed; the rule is consulted, not re-spelled.
  - Execution state: performed

- [x] E-03 REFUSE IN `aw rename plans` FOR THE SAME REASON, which the backlog item's body omits even though its title says "aw group/rename". Measured at HEAD: `aw rename plans ccc333 --order 0 --apply` renamed a `Kind: child` from `-02-` to `-00-` and wrote `- Order: 0`, exit 0.
  `run_mv` IS A SEPARATE WRITE SITE AND E-02'S CHECK CANNOT REACH IT. It resolves its own order (explicit `--order`, else front-matter `- Order:`, else the filename's `NN`, else 0) and builds its own `RenamePlan` without going through `plan_set_assign`. It already reads the plan's text and holds the resolved `order`, so the check has everything it needs locally.
  CALL THE SAME PREDICATE E-02 CALLS. Two verbs refusing the same state with two comparisons is the drift this plan exists to remove; the point of consulting `ipd_schema` is that there is ONE rule.
  `run_mv` WAS DELIBERATELY LEFT BYTE-UNCHANGED BY `23tub-baq26` AND THAT IS NOT A REASON TO SKIP IT HERE. That plan excluded it because it was ALREADY CORRECT for Order PRESERVATION (`93naq-mos43`). Order VALIDITY is a different property and `run_mv` has never had it. Do not touch its preservation tiers or its date handling.
  - Depends on: E-02
  - Expected outcome: `aw rename plans <child> --order 0` exits 2 and writes nothing; its Order-preservation and date behavior are unchanged; both verbs refuse through one predicate.
  - Execution state: performed

- [x] E-04 PROVIDE `--allow-invalid-order` AND DECLARE IT, so a deliberate act remains possible and the declared flag surface cannot drift from the parser. The backlog item's message criterion presumes an override exists ("so an operator can pass a deliberate override or fix the Order"), and a refusal with no escape hatch on a REPAIR verb is the failure mode the item's second reason warns about.
  THIS IS THE ONE PLACE THIS PLAN GOES BEYOND ITS ITEM'S ACCEPTANCE CRITERIA, STATED PLAINLY RATHER THAN BURIED (F-14, checked at review against the item text). The item lists exactly THREE criteria (refuse only on `Kind: child` with resolved Order 0; permit an orchestrator at 0 unconditionally with a test; name the plan and the rule in the message) and a new FLAG is not among them: the item's phrase "pass a deliberate override" PRESUMES an override rather than commissioning one. The plan's own OQ-01 refuses the orchestrator mirror on scope-fidelity grounds, so adding an undemanded flag while refusing an undemanded rule needs its reason said out loud. THE REASON, which review judged sufficient: a refusal with NO escape hatch on a verb the item itself identifies as a REPAIR path can make a repair impossible, which is the item's own second reason for hesitating, and a new public flag is far cheaper to add now than after an operator is stuck. If a reviewer or the maintainer disagrees, the right cut is to drop E-04 entirely and let the message say "fix the Order", NOT to keep the flag undeclared: an accepted-but-undeclared flag is the drift `command_surface` exists to prevent. Raise it on this item, not on E-02 or E-03, which the item does commission.
  DECLARE IT IN `command_surface.py`, NOT ONLY IN THE PARSER. The `rename` and `group` `CommandDeclaration` entries each carry a `legacy_flags` tuple, and `tests/test_command_surface_declarations.py` asserts zero undeclared parser leaves while `tests/test_prompts_new.py` and `tests/test_backlog_handoff_close.py` both pin `set(decl.legacy_flags) - accepted == set()` for their own verbs. Add the flag to BOTH declarations and assert the same subset property for `rename` and `group`, so this plan leaves the verbs pinned rather than merely working.
  ONE FLAG ON THE SHARED PARSER, AND IT LANDS ON SIX VERBS, NOT TWO. The `--order` flag these verbs share is registered once in a loop over the noun-verb parsers with the help text "Order NN (rename/group). Omit it to PRESERVE each artifact's existing Order; give it to renumber the named artifacts sequentially from NN." Register the override the same way and word its help to name the rule it overrides. BUT KNOW WHAT THAT LOOP COVERS BEFORE YOU WRITE IN IT (F-13, measured at review): the loop iterates SIX verbs (`check`, `find`, `search`, `index`, `rename`, `group`), so a flag added there is ACCEPTED by all six. Verified: `--order` already parses on `aw check plans --order 3` and on `find`/`search`/`index` too, where it means nothing. That is the shipped state and this plan does not have to fix it, but it has two consequences you must handle rather than discover. FIRST, do NOT add `--allow-invalid-order` to the `check`/`find`/`search`/`index` DECLARATIONS to make some symmetry argument: the subset assertion runs DECLARED minus ACCEPTED (verified at review: `set(decl.legacy_flags) - accepted == set()` passes today for both `rename` and `group`), so declaring it only on the two verbs that ACT on it is both correct and sufficient, and an over-declaration on a read verb would assert a flag that verb honors when it does not. SECOND, if registering inside the shared loop reads as too blunt, gate the `add_argument` on `_verb in ("rename", "group")` inside that same loop, which is a pattern the loop ALREADY uses (`if _verb != "search"` guards `--status`); prefer that, and say which you chose.
  NO `exit_contract` EDIT IS NEEDED, WHICH REVIEW CHECKED RATHER THAN ASSUMING. Both the `rename` and `group` `CommandDeclaration` entries already carry `exit_contract=(0, 2)`, so the new exit-2 refusal is inside the declared contract and `tests/test_command_surface_declarations.py` cannot trip on it. Confirm this rather than editing it.
  THE OVERRIDE MUST STILL WRITE A VALID-BY-SOME-OTHER-ROUTE FILE OR SAY SO LOUDLY. With the flag passed, the write proceeds and the result WILL fail `aw ipd lint` with `IPD-M104`; print a note saying which plan and which rule was overridden, so the operator is not surprised by a later lint failure.
  - Depends on: E-03
  - Expected outcome: `--allow-invalid-order` permits the refused write with a note naming the plan and rule; it is declared in `command_surface.py` for both verbs; the declared-versus-accepted subset assertion passes for both.
  - Execution state: performed

### Task group 3: prove it, including what must not move

- [x] E-05 PROVE NOTHING ELSE MOVED, because `plans_refs` backs several verbs and is imported by two sibling backends.
  RUN THE SUITE BARE (`python3 -m pytest`) BEFORE AND AFTER AND JUDGE ON THE DELTA, never on an absolute count. Do NOT add flags: `pyproject.toml` `addopts` already supplies `-q -n auto --dist=worksteal -m 'not slow'`; `-n0` makes this suite several times slower, a second `-q` suppresses the very summary line this plan requires you to paste, and `-p no:randomly` disables the order randomization that surfaces order-dependence. Paste both summary lines. Criterion: AFTER minus BEFORE is EMPTY. Do not fix a pre-existing failure, and if one appears, state whether it is environmental with the evidence.
  PROVE THE SIBLING BACKENDS ARE BYTE-UNCHANGED: `git diff --stat` over `agent_workflows/research_refs.py` and `agent_workflows/artifact_rename.py`, both empty. Both import `MutationResult` FROM `plans_refs`, so a changed return shape would break them silently; neither has a `- Kind:` field in its records, so neither is in scope. Do NOT extract a cross-backend helper.
  PROVE `plan_set_assign`'s PRESERVATION BEHAVIOR SURVIVES, which is `23tub-baq26`'s guarantee and the reason the accidental path is already closed: a bare regroup with no `--order` must still write each plan's own Order on both branches. Note that `23tub-baq26`'s own regression tests are GONE - `tests/test_awnaming_grammar_and_producers.py` was deleted wholesale in commit `19313eed` ("test: trim test suite from 9,136 to under 2,000 tests"), so `PlansGroupPreservesOrderTests` and `PlansMvPreservesOrderAndDateTests` no longer exist and `grep -rn '_preserved_order' tests/` is empty. E-01's bare-regroup guard case is therefore the ONLY pin on that behavior; do not treat it as redundant.
  DO NOT REGROUP OR RENAME ANY REAL PLAN AS A TEST. Fixtures and throwaway repos only. Prove it: `git status --porcelain .aw/records/plans/` shows no rename beyond this plan's own file, and no `INDEX.json`/`INDEX.md` churn is committed (those are generated output no `aw` verb commits).
  `aw sanitize --agent` CLEAN, and measure exit codes UNPIPED (`cmd >/dev/null 2>&1; echo $?`).
  - Depends on: E-04
  - Expected outcome: empty bare-suite delta with both summary lines pasted; both sibling backends byte-unchanged; preservation behavior still pinned; no real plan mutated; sanitizer clean.
  - Execution state: performed

## Project conventions discovered (Step 0)

Every claim here was measured at HEAD `62871f64` by running the real CLI in throwaway git repos with `PYTHONPATH` pinned to this lane. Cite by SYMBOL; the offsets below are appended to a symbol and are not load-bearing.

- THE RULE ALREADY EXISTS IN ONE PLACE AND IS OWNED BY THE SCHEMA. `ipd_schema.validate_metadata` emits `MetaError("Order", "child Order must be an integer >= 1")` when `kind == KIND_CHILD and order_val < 1`, and the mirror `MetaError("Order", "orchestrator Order must be 0")` beside it. `ipd_lint.check_metadata` routes both to `C_META_FIELD` (`IPD-M104`). Consult this; do not re-spell it.
- THE RULE IS KIND-CONDITIONAL AND SILENT WHEN `Kind` IS ABSENT. `validate_metadata` reads `kind = fields.get("Kind")` with no default, so a plan with no `- Kind:` line gets neither Order error. Measured: 102 plans in this tree carry no `- Kind:` line (100 `executed/`, 2 `not-executed/`), and a seeded `Kind`-less plan regrouped to Order 0 lints with exit 1 but NO `IPD-M104`. Note `ipd_lint._kind` DOES default to `KIND_CHILD`, but only for HEADING selection, not for the Order rule; do not borrow that default here.
- A THIRD VERB ALREADY CONSULTS THE RULE, AND RE-SPELLS IT. `ipd_authoring.run_scaffold` refuses with `error: child Order must be >= 1` (and `error: orchestrator Order must be 0`), which is a SECOND spelling of the schema's message, already textually diverged from it. Measured: `aw ipd scaffold --kind child --set sc --order 0` exits 2 and writes nothing. Do not add a third spelling.
- `aw group plans`'s ORDER IS RESOLVED ONCE, ABOVE THE `rename` SPLIT. `plans_refs.plan_set_assign` computes `order = (start_order + i) if start_order is not None else _preserved_order(src.name, text)` and feeds BOTH the clustering `RenamePlan` and the metadata-only `RenamePlan(src, src, id6, order=order)`. One check there covers both branches, which is what `23tub-baq26`'s F-11 shows is necessary: the metadata-only path writes an `- Order:` its own filename contradicts, measured again here (`- Order: 0` under a `-03-` name).
- `aw rename plans` IS A SEPARATE WRITE SITE WITH ITS OWN RESOLUTION. `plans_refs.run_mv` resolves explicit `--order`, else the front-matter `- Order:`, else the filename's `NN`, else 0, and builds its own `RenamePlan` without calling `plan_set_assign`. Measured to write the invalid state: `aw rename plans ccc333 --order 0 --apply` produced `-00-` and `- Order: 0` on a `Kind: child`, exit 0.
- AN EXPLICIT `--order 0` ON A MULTI-PLAN CALL IS LEGITIMATE AND WORKS TODAY. Measured: `aw group plans ggg777 eee555 fff666 --set asmset --order 0 --rename --apply` with the orchestrator named first yields `-00-`, `-01-`, `-02-`, exit 0, all valid. This is why the refusal must key on each plan's RESOLVED order, never on the flag value.
- AND THE ACCIDENTAL PATH IS ALREADY CLOSED, WHICH IS WHY THIS IS NARROW. `23tub-baq26` made an absent `--order` PRESERVE each plan's own Order via `_preserved_order`. Measured: a bare `aw group plans iii999 --set bareset --rename --apply` on a plan at Order 4 keeps `-04-` and `- Order: 4`. Only an EXPLICIT `--order 0` can reach the refusal.
- THE SWEEP NOW SEES THE STATE BUT DOES NOT GATE ON IT, WHICH IS THE FACT THAT CHANGED SINCE THE ITEM WAS FILED. `54vor-paz95` executed, so `check_engine.check_ipd_lint_reach` runs the real `ipd_lint.lint_file` at the `author` checkpoint. Measured on a corrupted probe: `aw check plans` reports `check.ipd-lint-diagnostic` with `IPD-M104 Order: child Order must be an integer >= 1` in its detail, at `"severity": "info"`, while printing `✓ CONFORMS 2 plans checked` and exiting 0. So the item's "nothing in a repo-wide sweep reports it" is now stale; "nothing in a repo-wide sweep REFUSES it" is the accurate form.
- THE SPEC THE ITEM CITES FOR ITS SECOND REASON IS SUPERSEDED. `77sin-div76` (`.aw/records/specs/superseded/20260827-setidunique-01-77sin-div76-setid-uniqueness-across-types-and-graduation-links.spec.md`) is `Status: superseded`, retired 2026-09-10, replaced by `53kus-woy60`, whose history entry records the maintainer REVERSING the central invariant: a setid is a shared cross-type topic label. `53kus-woy60` keeps the recovery command for the surviving within-type case only.
- THE REFUSAL MUST RETURN `MutationResult(2)`, THE SHAPE THE ROUTER EXPECTS. `run_set_assign` already returns `MutationResult(2)` for an empty selector, an over-long setid, and a `plan_set_assign` error. `MutationResult`'s own docstring records that the self-commit offer is placed ONCE at the dispatch site "never inside a shared backend, or `aw group research` would double-fire", and both `research_refs` and `artifact_rename` import the type FROM `plans_refs`. Do not change it.
- A NEW FLAG MUST BE DECLARED, NOT MERELY PARSED. `command_surface.py` carries a `CommandDeclaration` for `rename` and for `group`, each with a `legacy_flags` tuple including `--order`; `tests/test_command_surface_declarations.py` asserts zero undeclared parser leaves, and `tests/test_prompts_new.py` / `tests/test_backlog_handoff_close.py` each pin `set(decl.legacy_flags) - accepted == set()` for their verb. The shared `--order` flag is registered once in a loop over the noun-verb parsers with help "Order NN (rename/group). Omit it to PRESERVE each artifact's existing Order".
- `23tub-baq26`'s REGRESSION TESTS NO LONGER EXIST. `tests/test_awnaming_grammar_and_producers.py` was deleted wholesale in commit `19313eed` ("test: trim test suite from 9,136 to under 2,000 tests"), taking `PlansGroupPreservesOrderTests` and `PlansMvPreservesOrderAndDateTests` with it; `grep -rn '_preserved_order' tests/` is empty. The surviving home for this work is `tests/test_group_verb_policy.py`, which drives `aw group` for every registered backend in a temp git repo via `cli.main` in-process.
- THAT FILE'S HELPER CANNOT BE REUSED. `_run_group` hardcodes the selector `zzzzzz`, passes no `--apply`, and takes no `--order`; no test in the file seeds a plan. `92koq-jus11` recorded the identical finding as its PR-901 for the research side. Write a new helper.
- THE EDITABLE INSTALL POINTS AT THE MAIN CHECKOUT. `40fev-yan31` records that a `-m agent_workflows` subprocess from a lane imports the MAIN tree, so a test can PASS while the tree under test is unfixed. `tests/test_group_verb_policy.py` sidesteps this by calling `cli.main` in-process; every measurement in this plan pinned `PYTHONPATH`.
- SHARED CHECKOUT, SUITE RUNS BARE. Other agents and humans work concurrently here; 68 plans are pending. Run `python3 -m pytest` with no added flags and judge the DELTA.

## Findings

Every row was measured at HEAD `62871f64` by running the real CLI, not by reading the backlog item.

| Id | Severity | Area | What | Evidence |
|---|---|---|---|---|
| F-01 | MEDIUM | the gap is real and reproduces on `aw group` | `aw group plans bbb222 --set newset --order 0 --rename --apply` on a seeded `Kind: child` at Order 1 exits 0 with no warning, producing `20260920-newset-00-bbb222-...` and `- Order: 0`; `aw ipd lint` on the result exits 1 with `! IPD-M104: Order: child Order must be an integer >= 1`. | throwaway repo, `PYTHONPATH` pinned to this lane |
| F-02 | MEDIUM | and on the metadata-only branch, where it is worse | `aw group plans ddd444 --set metaset --order 0 --apply` (no `--rename`) wrote `- Order: 0` while the filename kept `-03-`, so the file contradicts its own name. Same shape `23tub-baq26` F-11 found for the preservation defect. | same probe |
| F-03 | MEDIUM | **and on `aw rename`, which the item's body never considers** | `aw rename plans ccc333 --order 0 --apply` renamed `-02-` to `-00-` and wrote `- Order: 0` on a `Kind: child`, exit 0. The item's title says "aw group/rename" but every reason it gives reasons only about `group`. `23tub-baq26` left `run_mv` byte-unchanged because it was already correct for Order PRESERVATION; Order VALIDITY is a different property it never had. | same probe; `run_mv` read |
| F-04 | HIGH | **a legitimate multi-plan case uses `--order 0` and must not break** | `aw group plans ggg777 eee555 fff666 --set asmset --order 0 --rename --apply` with the ORCHESTRATOR named first correctly produced `-00-`/`-01-`/`-02-`, exit 0, every plan valid. So a refusal keyed on `start_order == 0` breaks working documented behavior; it must be evaluated PER PLAN after `order = start_order + i`. The item names the orchestrator-at-0 risk but not this one. | same probe |
| F-05 | HIGH | **102 plans carry no `- Kind:` line, and the schema is silent on them** | `ipd_schema.validate_metadata` does `kind = fields.get("Kind")` with no default, so a `Kind`-less plan at Order 0 gets NO `IPD-M104`; measured on a seeded `Kind`-less plan regrouped to Order 0 (lint exit 1, no `M104`, re-verified at review). Census: 100 in `executed/`, 2 in `not-executed/`, 0 in `pending/`. THE NUMERATOR AND SPLIT ARE STABLE FACTS ABOUT LEGACY FILES AND RE-MEASURED IDENTICAL AT REVIEW; THE DENOMINATOR IS A LIVE COUNT AND HAS ALREADY MOVED, 950 at authoring to 1033 at review one day later, which is why it is no longer quoted as a ratio. The claim that matters does not depend on it: SOME plans legitimately carry no `Kind`, so the refusal must require `Kind: child` PRESENT and never infer it. Note `ipd_lint._kind` defaults to `KIND_CHILD` but only for heading selection. | `validate_metadata` read; census over `.aw/records/plans/**/*.ipd.md`, re-run at review |
| F-06 | MEDIUM | **the item's second reason cites a SUPERSEDED spec** | The item argues a refusal is risky because `aw group ... --set <new>` is "the RECOMMENDED RECOVERY for a setid collision (spec 77sin-div76 I4)". `77sin-div76` is `Status: superseded`, retired 2026-09-10; `53kus-woy60` reversed its central invariant (a setid is a shared cross-type topic label) and keeps the recovery for the surviving within-type case only. The concern narrows but does not vanish, and a repair passing no `--order` cannot trip the refusal at all. | both spec files read |
| F-07 | MEDIUM | **the counter-argument is now STRONGER than the item states** | The item says `aw check plans` and bare `aw check` "both exit 0, so nothing in a repo-wide sweep reports it (the reachability half of that is 54vor-paz95's subject)". `54vor-paz95` HAS EXECUTED. Measured: `aw check plans` DOES report `check.ipd-lint-diagnostic` carrying `IPD-M104 Order: child Order must be an integer >= 1`, but at `"severity": "info"`, printing `✓ CONFORMS 2 plans checked`, exit 0. Visible, not gating. | `--json` output on the corrupted probe; `54vor-paz95` is in `executed/` |
| F-08 | LOW | a third verb already consults the rule, and re-spells it | `aw ipd scaffold --kind child --set sc --order 0` exits 2 with `error: child Order must be >= 1` and writes nothing. That string is `ipd_authoring.run_scaffold`'s own, already diverged from `ipd_schema`'s "child Order must be an integer >= 1". Two spellings exist; do not add a third. `tests/test_ipd_schema.py` pins the schema's exact text. | CLI run; both sites read |
| F-09 | LOW | the accidental path really is closed, so this is genuinely narrow | A bare `aw group plans iii999 --set bareset --rename --apply` on a plan at Order 4 kept `-04-` and `- Order: 4`, confirming `23tub-baq26`'s `_preserved_order`. Only an EXPLICIT `--order 0` reaches the refusal, which is why the item's FIRST reason is correct and why this is `low` priority rather than a bug. | same probe |
| F-10 | LOW | the preview advertises the invalid write too | `aw group plans kkk111 --set pv --order 0 --rename` (no `--apply`) printed `--- would rename ... -> 20260920-pv-00-kkk111-prev.ipd.md ---` and exited 0. Placing the check in `plan_set_assign` fixes preview and apply together, since it runs before the `apply` branch; assert it rather than assume it. | same probe |
| F-11 | LOW | **the ORCHESTRATOR mirror is equally unguarded** | `aw group plans hhh888 --set orchset --order 5 --rename --apply` moved an ORCHESTRATOR to `-05-` with `- Order: 5`, exit 0; `aw ipd lint` then exits 1 with `! IPD-M104: Order: orchestrator Order must be 0`. The same class of defect in the same two verbs, reached from the other side. Not in this plan's fence (the item scopes the child case), but it must be FILED rather than gestured at, or a reader will believe the class is closed. | same probe |
| F-15 | LOW | **ADDED AT REVIEW: a minimal seeded probe plan fails `aw check` for an unrelated reason** | A seeded fixture carrying no `- Item-Dependencies:` line makes `aw check plans` report `check.ipd-missing-dependency-statement` at severity ERROR and EXIT 1, which is nothing to do with the Order rule. Review hit this while re-measuring F-07 and had to add the line before the M104-at-`info` verdict could be seen at all; with it added, `aw check plans` printed `✓ CONFORMS 2 plans checked` and exited 0 exactly as F-07 claims. An executor seeding minimal fixtures and asserting on `aw check`'s exit code will read this as their own regression. | probe repo with and without the line, `--json` diagnostics compared |
| F-13 | MEDIUM | **ADDED AT REVIEW: the shared parser loop covers SIX verbs, so E-04's flag lands on four verbs that cannot honor it** | The loop E-04 writes into iterates `check`, `find`, `search`, `index`, `rename`, `group`. Verified that `--order` ALREADY parses on all six: `aw check plans --order 3` accepts it, as do `find`, `search` and `index`, where it is inert. So an unguarded `add_argument` for `--allow-invalid-order` gives four read verbs a flag they ignore. Two consequences E-04 must handle rather than discover: declare the new flag ONLY on the `rename`/`group` declarations (the subset assertion is DECLARED minus ACCEPTED, verified `set()` today for both, so a narrow declaration passes and an over-declaration would claim a verb honors a flag it does not), and prefer gating the registration on `_verb in ("rename", "group")`, a pattern the same loop already uses for `--status` (`if _verb != "search"`). ALSO CHECKED SO IT IS NOT EDITED NEEDLESSLY: both declarations already carry `exit_contract=(0, 2)`, so the new exit-2 refusal needs no contract change. | `_build_parser()` driven per verb with `--order 3`; the loop's own `if _verb != "search"` guard read; `set(decl.legacy_flags) - accepted` computed for both verbs |
| F-14 | LOW | **ADDED AT REVIEW: the override flag is the one thing this plan adds beyond its item's acceptance criteria, and the plan did not say so** | The backlog item lists exactly THREE criteria (refuse only on `Kind: child` with resolved Order 0; permit an orchestrator at 0 unconditionally with a test; name the plan and the rule in the message). A new FLAG is not among them; the item's phrase "pass a deliberate override" PRESUMES one exists rather than commissioning it. Since OQ-01 refuses the orchestrator mirror precisely on scope fidelity, adding an undemanded flag while refusing an undemanded rule is an asymmetry that needs its reason stated. Review judged the reason sufficient (a refusal with no escape hatch on a verb the item itself calls a REPAIR path can block a repair, which is the item's own second hesitation) but it must be argued, not assumed, and the fallback if a reviewer disagrees is to drop E-04 whole rather than ship an undeclared flag. | the item's `IF BUILT` criteria read verbatim against E-04 |
| F-12 | LOW | `23tub-baq26`'s own regression coverage is gone | `tests/test_awnaming_grammar_and_producers.py` was deleted in commit `19313eed`, so `PlansGroupPreservesOrderTests` and `PlansMvPreservesOrderAndDateTests` no longer exist and `grep -rn '_preserved_order' tests/` is empty. The preservation guarantee this plan must not break is currently UNPINNED; E-01's bare-regroup case is its only pin. | `git show --stat 19313eed`; grep |

## Proposed changes (ordered, validatable)

1. Pin the gap as two failing tests (one per verb) and the four must-not-break cases as passing guards, in `tests/test_group_verb_policy.py` with a new helper (E-01).
2. Refuse in `plan_set_assign`, per plan, after the order is resolved and above the `rename` split, consulting `ipd_schema`'s rule rather than re-spelling it, returning `MutationResult(2)` and covering preview (E-02).
3. Refuse in `run_mv` through the same predicate, leaving its preservation tiers and date handling untouched (E-03).
4. Add `--allow-invalid-order` on the shared noun-verb parser, deciding and STATING whether it is gated to `rename`/`group` or registered across all six verbs that loop covers (F-13), declare it in `command_surface.py` for `rename` and `group` ONLY, and pin the declared-versus-accepted subset property (E-04). No `exit_contract` edit: both declarations already admit exit 2.
5. Prove the bare-suite delta is empty, both sibling backends are byte-unchanged, preservation still holds, and no real plan was mutated (E-05).

## Deferred / out of scope (with reason)

- THE ORCHESTRATOR MIRROR (F-11): `--order 5` on a `Kind: orchestrator` writes `- Order: 5` through both verbs and lints `IPD-M104: orchestrator Order must be 0`. It is the same defect from the other side and the fix would be one more clause in the same predicate, but the backlog item scopes the CHILD case and its acceptance criteria say "permit an orchestrator at 0 unconditionally", so widening to police orchestrators would exceed what was decided. FILED AT AUTHORING with its full measurement and both of this plan's hard constraints, rather than left as an obligation on the executor.
  - Carrier: 38mub-kug35
- `IPD-M104`'s SEVERITY IN `aw check` (F-07): the diagnostic is reported at `severity: info` under the umbrella `check.ipd-lint-diagnostic`, so a tree containing an invalid plan still prints `✓ CONFORMS` and exits 0. Whether a schema ERROR should surface as `info` in the sweep is a policy question about `54vor-paz95`'s deliberate one-umbrella-code design (which records that the underlying code travels in the detail), not about these two verbs. Raising it would change the verdict of every `aw check` run in the repository.
  - Carrier-Declined: NO DEFECT IS ASSERTED HERE. `54vor-paz95`'s executed plan records the umbrella-code choice as deliberate with its reasoning; this row records that the severity was OBSERVED and deliberately not changed, so there is nothing outstanding for a carrier to carry. If a maintainer wants the sweep to gate on `IPD-M104`, that is a new decision on `54vor-paz95`'s design and not a gap this plan found.
- `run_scaffold`'s DUPLICATE SPELLING (F-08): `ipd_authoring.run_scaffold` re-spells the rule as `child Order must be >= 1`, textually diverged from `ipd_schema`'s `child Order must be an integer >= 1`. If E-02 extracts a shared predicate, pointing `run_scaffold` at it is a natural one-line follow-on, but it is NOT required and `ipd_authoring.py` is deliberately absent from `Scope-Paths`: `run_scaffold` already REFUSES correctly, so changing it alters only a message string, and that string may be pinned by tests. State in the execution record whether you did it; if not, no filing is owed, since no behavior is wrong.
  - Carrier-Declined: NOTHING IS BROKEN. Both spellings refuse the same state; only the wording differs, and `run_scaffold`'s refusal is already correct. This row records a cosmetic unification that was considered and left alone, not a deferred defect.
- `research_refs.run_set_assign` AND `artifact_rename.run_group_generic`: neither tree's records carry a `- Kind:` field, so `ipd_schema`'s kind-conditional Order rule has nothing to evaluate there and no analogous refusal exists to port. Both are read-only here and must be byte-unchanged (V-05). Do NOT extract a cross-backend helper; both import `MutationResult` from `plans_refs` and a shared-helper refactor would drag two more verbs' behavior inside this fence.
  - Carrier-Declined: NOT A DEFERRED DEFECT. The rule is plan-specific by construction (it keys on `Kind: child`, a field only IPDs carry), so there is no equivalent gap in those backends to hand on. Their SEPARATE Order-preservation defect is `92koq-jus11`'s, named below.
- `aw group research`'s ORDER-PRESERVATION DEFECT: the byte-identical `start_order=start if start is not None else 0` collapse `23tub-baq26` removed from `plans_refs` still lives in `research_refs`. It is a different defect (preservation, not validity) in a different tree and it already has an authored plan.
  - Carrier: 92koq-jus11
  - Carrier-Evidence: .aw/records/plans/executed/20260928-fixresorder-01-92koq-jus11-preserve-each-research-record-order-in-aw-group-research-the.ipd.md
- `aw group plans`'s DATE FALLBACK: `plan_set_assign` derives the name date from `_plan_date(text)`, whose no-match fallback is the literal `20260101`. Measured and deferred by `23tub-baq26` F-13; already carried.
  - Carrier: 26kec-mix28
  - Carrier-Evidence: .aw/records/plans/executed/20260929-planfixdate-01-26kec-mix28-resolve-a-plan-filename-date-from-the-name-before-inventing.ipd.md
- SWEEPING OR REPAIRING ANY EXISTING PLAN: none needs it. Measured across every plan in `.aw/records/plans/**`, ZERO carry both `- Kind: child` and `- Order: 0` (re-verified at review over 1033 plans; the authoring run said 950, which is the same answer over a smaller tree, so RE-MEASURE rather than trusting either count). If the executor finds one, REPORT it rather than regrouping another party's plan in a shared checkout.
  - Carrier-Declined: THE SET IS EMPTY, measured rather than assumed, so a carrier would point at nothing. The refusal this plan builds is preventive.
- RESTORING `tests/test_awnaming_grammar_and_producers.py` (F-12): commit `19313eed` deleted it deliberately as part of a suite-wide trim, and re-adding 797 lines of another decision's coverage inside this plan would be a scope grab. E-01's bare-regroup guard re-pins the one preservation behavior this plan could break.
  - Carrier-Declined: DELIBERATE PRIOR DECISION, NOT A GAP THIS PLAN OPENED. The trim was a recorded maintainer-level change to the suite; whether its removed coverage should return in some form is a question about that decision, and this plan's own tests cover the behavior it touches.

## Scope check

- Over-scope: none. One kind-conditional predicate, consulted at two existing write sites, plus one override flag and its declaration.
- Scope-Paths justification: `agent_workflows/plans_refs.py` holds both write sites (`plan_set_assign`, where the order is resolved above the `rename` split and therefore covers both branches, and `run_mv`, which resolves its own) and `apply_renames`'s preview. `agent_workflows/cli.py` holds the shared noun-verb parser loop that registers `--order` for `rename`/`group` and is where `--allow-invalid-order` must be registered. `agent_workflows/command_surface.py` holds the `rename` and `group` `CommandDeclaration` entries whose `legacy_flags` tuples must gain the new flag, or `tests/test_command_surface_declarations.py`'s zero-undeclared-leaves assertion and the declared-versus-accepted subset property both go stale. `tests/test_group_verb_policy.py` is the surviving file that drives `aw group` for every backend in a temp git repo and is where E-01's six cases belong, `23tub-baq26`'s own test file having been deleted (F-12). `agent_workflows/ipd_schema.py` is deliberately NOT declared: the rule and its message live there, are pinned by `tests/test_ipd_schema.py`, and are to be CONSULTED, not edited; if E-02 concludes a predicate must be extracted INTO that module, that is a scope change requiring a `--scope-reason` at finalize and it should be raised at review rather than done silently. `agent_workflows/ipd_authoring.py` is likewise not declared (see the deferred row on its duplicate spelling), and `agent_workflows/research_refs.py` / `agent_workflows/artifact_rename.py` are not declared because they are read-only here and a declared-but-unmodified path would owe a `--scope-ack`.
- Under-scope, stated rather than left as `none`: this plan does not police an orchestrator at a nonzero Order (F-11, filed), does not change `IPD-M104`'s severity in `aw check` (F-07), does not unify `run_scaffold`'s duplicate message (F-08), does not touch either sibling backend, does not fix `aw group research`'s preservation defect or the date fallback, does not sweep any existing plan (measured: zero need it), and does not restore the deleted test file. Each is excluded with a reason above.
- Over-scope, ONE ITEM, NAMED RATHER THAN DEFENDED AS NONE (F-14): `--allow-invalid-order` (E-04) is not among the backlog item's three acceptance criteria, which commission the refusal, the orchestrator-at-0 permission plus its test, and the message content, and nothing else. The item's "pass a deliberate override" PRESUMES an override rather than asking for one. It is retained because a refusal with no escape hatch on a verb the item itself identifies as a REPAIR path can block a repair, which is the item's own second reason for hesitating, and because a public flag is cheaper to add now than after an operator is stuck. The asymmetry with OQ-01, which refuses an undemanded RULE on scope-fidelity grounds while E-04 adds an undemanded FLAG, is real and is resolved this way deliberately: a flag WIDENS what an operator may do and cannot make a previously valid call fail, whereas the orchestrator rule would NARROW it and could. A reviewer preferring strict fidelity should drop E-04 whole (E-04 says how), not leave the flag accepted-but-undeclared.
- ALSO IN SCOPE AND EASY TO MISS: E-04's flag registration touches a parser loop shared by SIX verbs (F-13), so `agent_workflows/cli.py` is declared not merely for one `add_argument` but for a decision about which verbs accept the flag. That decision is the executor's to make and to state, and it must not silently give four read verbs a flag they ignore.

## Required tests / validation

- `python3 -m pytest` BARE before and after, both summary lines pasted, judged on the DELTA being EMPTY and never on an absolute count. Add no flags: `addopts` already supplies `-q -n auto --dist=worksteal -m 'not slow'`. If a pre-existing failure appears in both runs, say so and state the evidence for calling it environmental; do not fix another party's failure.
- THE TWO FAILING-FIRST TESTS shown FAILING at HEAD and PASSING after, with all four outputs pasted: `aw group plans <child> --set X --order 0 --rename --apply` and `aw rename plans <child> --order 0 --apply`, each on a seeded `Kind: child`. A test only ever run against the fixed code proves nothing about the gap.
- THE FOUR MUST-NOT-BREAK CASES passing, each asserted separately because each is a distinct way a careless refusal breaks the common case: orchestrator at `--order 0`; a `Kind`-less plan at `--order 0`; multi-plan `--order 0` with the orchestrator named first yielding `-00-`/`-01-`/`-02-`; and a bare regroup with no `--order` preserving each plan's own Order on BOTH branches.
- REFUSAL EXIT CODE AND WRITE-NOTHING PROOF: exit 2 measured UNPIPED (`cmd >/dev/null 2>&1; echo $?`), and the plan file byte-identical afterwards (content compared, not just the name), with the filename unchanged and no `INDEX.json`/`INDEX.md` rewrite.
- THE MESSAGE NAMES THE PLAN, THE RULE, AND THE OVERRIDE, which is the backlog item's own acceptance criterion. Assert on the plan's filename or id6 appearing, on the rule being identified, and on the override flag being named. Paste the actual message.
- PREVIEW REFUSES TOO: the same call without `--apply` exits 2 and prints no `--- would rename ... -00- ... ---` line.
- `--allow-invalid-order` PERMITS THE WRITE with a note naming the plan and the overridden rule, and the resulting file then lints with `IPD-M104` (assert on that CODE specifically, not on a clean lint exit: a probe plan also emits unrelated `IPD-H2xx` structural codes, so an exit-0 assertion can never pass).
- THE FLAG IS DECLARED, NOT MERELY ACCEPTED: `set(decl.legacy_flags) - accepted == set()` for BOTH the `rename` and `group` declarations, in the shape `tests/test_prompts_new.py` and `tests/test_backlog_handoff_close.py` already use (review verified both pass as `set()` today, so the assertion is a real pin and not a new one), plus `tests/test_command_surface_declarations.py` still reporting zero undeclared leaves. Declare it on those TWO verbs only and NOT on the four read verbs the shared loop also covers (F-13): the subset runs declared-minus-accepted, so a narrow declaration passes, while declaring it on `check`/`find`/`search`/`index` would assert those verbs honor a flag they ignore.
- SEEDED FIXTURES CARRY `- Item-Dependencies:` IF ANY ASSERTION TOUCHES `aw check` (F-15), or state that no assertion does. Without it a minimal probe plan makes `aw check plans` exit 1 on `check.ipd-missing-dependency-statement`, an error unrelated to the Order rule that reads as this plan's own regression.
- BOTH SIBLING BACKENDS BYTE-UNCHANGED: `git diff --stat` over `agent_workflows/research_refs.py` and `agent_workflows/artifact_rename.py`, both empty, pasted.
- `MutationResult` SHAPE UNCHANGED, since the noun-verb router consumes it to place the self-commit offer once and two other backends import it from here.
- NO REAL PLAN MUTATED: `git status --porcelain .aw/records/plans/` showing no rename beyond this plan's own file.
- THE ORCHESTRATOR-MIRROR ITEM FILED (F-11), with its measurement; paste the backlog id.
- `aw sanitize --agent` clean.

## Spec / documentation sync

NO SPEC FILE IS AMENDED and the reason is that the rule is not changing: `ipd_schema.validate_metadata` already forbids a `Kind: child` at Order 0 and `ipd_lint` already reports it as `IPD-M104`. This plan moves WHERE that existing rule is enforced (to two write sites) and adds no new contract. Accordingly no `.spec.md` path appears in `Scope-Paths`, so the runners' declared-spec-edit announcement should report none for this plan; if an executor finds itself needing to edit a spec, that is a scope change to raise, not to absorb.

THE `--order` HELP TEXT IS SHARED and currently reads "Order NN (rename/group). Omit it to PRESERVE each artifact's existing Order; give it to renumber the named artifacts sequentially from NN." It must gain the constraint, because an operator reading it today has no way to know an explicit `0` can now be refused for a child. Word it so the kind-conditionality is explicit (an orchestrator at 0 is correct), and remember this one string lands on SIX verbs at once, not two (F-13): the same loop registers it for `check`, `find`, `search` and `index`, where `--order` is already accepted and inert, so the sentence must not read as though every verb it appears under enforces the rule. Its existing text already says "(rename/group)", which is the pattern to follow. The separate `aw research set-assign --order` string ("Starting NN (default 0).") belongs to `92koq-jus11` and must not be touched here.

`--allow-invalid-order`'s OWN HELP must name the rule it overrides and warn that the resulting file will fail `aw ipd lint` with `IPD-M104`, so the escape hatch does not read as a way to make the problem go away.

`plan_set_assign`'s AND `run_mv`'s DOCSTRINGS must state the new refusal. `plan_set_assign`'s already documents the `Optional[int]` sentinel that `23tub-baq26` introduced; add that a resolved Order of 0 on a `Kind: child` is now refused rather than written, and cross-reference the other verb, so a future reader who changes one finds the other. `run_mv`'s docstring-level comment already cites `93naq-mos43` for preservation; add the validity refusal beside it and name this plan's id6.

## Open questions

### OQ-01: Should the refusal also cover an orchestrator at a nonzero Order, or is filing it the right call?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: FILE IT, do not build it here, and the reasoning is scope fidelity rather than effort. Measured (F-11): `aw group plans <orch> --set X --order 5 --rename --apply` writes `- Order: 5` onto a `Kind: orchestrator` and the result lints `IPD-M104: orchestrator Order must be 0`, so the mirror gap is real and one more clause in the same predicate would close it. But the backlog item this plan graduates from decided exactly one question, and its acceptance criteria are explicit that an orchestrator at 0 must be "permitted unconditionally" - they say nothing about policing orchestrators elsewhere, and the item's own third reason warns that this conditionality is "easy to get wrong". Adding an unasked second rule to a `low`-priority followup is how a narrow plan becomes unreviewable. The honest deliverable is the measurement plus a filed item, which is the same shape `23tub-baq26` used for the two defects it measured and deferred (`70roy-dav17`, `95bug-fez61`). Non-blocking because nothing in E-01..E-05 depends on the answer.

### OQ-02: Where should the shared predicate live, given that `ipd_schema.py` is deliberately outside `Scope-Paths`?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: RESOLVED AT AUTHORING BY MEASUREMENT, not left to the executor: CALL `ipd_schema.validate_metadata` WITH A MINIMAL FIELD MAP CARRYING THE PLAN'S OWN `Kind` AND THE RESOLVED ORDER, AND LOOK FOR AN `Order` `MetaError`. This reuses the rule verbatim, needs no edit to `ipd_schema.py` (which is why that file stays out of `Scope-Paths`), and adds no new comparison, so the third spelling F-08 warns about never appears. VERIFIED to give the right answer on all four cases that matter, run against this lane's source: `validate_metadata({'Kind':'child','Set':'x','Order':'0'})` yields exactly `[('Order', 'child Order must be an integer >= 1')]`; `Kind: orchestrator` at `Order: 0` yields `[]`; a map with NO `Kind` key at `Order: 0` yields `[]`, which is precisely the silence F-05 requires for the 102 `Kind`-less plans; and `Kind: child` at `Order: 1` yields `[]`. FILTER ON `e.field == "Order"` and do not treat the whole return value as the verdict: `validate_metadata` also reports unrelated missing required fields, so an executor testing truthiness of the full list would refuse every plan. TWO SHAPES WERE REJECTED. A local predicate in `plans_refs` delegating to `KIND_CHILD` and re-using the message string is cheaper but keeps a comparison outside the rule's owner, which is the drift this plan exists to remove. Extracting a predicate INTO `ipd_schema` is cleaner long-term but is a SCOPE CHANGE (that file is undeclared and `tests/test_ipd_schema.py` pins its message text), so it owes a `--scope-reason` at finalize; an executor who judges it necessary must raise it at review rather than absorb it.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: the two must-fail tests shown FAILING against HEAD source with the pytest output pasted (node ids and the failure lines), and the four guard tests shown PASSING at HEAD, proving each permitted case works BEFORE the refusal exists. State how the tests reached the code (in-process `cli.main`, or a subprocess with `PYTHONPATH` pinned to the tree under test) and why that route cannot be satisfied by the main checkout's module (`40fev-yan31`). Name the new helper and state that `_run_group` was not reused, with the reason.
  A SEEDED PROBE PLAN NEEDS `- Item-Dependencies:` IF ANY ASSERTION READS `aw check` (F-15, measured at review). A minimal seeded plan without that line makes `aw check plans` emit `check.ipd-missing-dependency-statement` at severity ERROR and exit 1, which has nothing to do with the Order rule and will read as a failure of this plan's own work. Review hit exactly this and had to add the line to isolate F-07's verdict. Either include `- Item-Dependencies: none` in every seeded fixture, or assert only on `aw group`/`aw rename`/`aw ipd lint` and never on `aw check`'s exit code; say which you did.
  - Observed evidence: Executed failing-first tests at HEAD showing failure, and guard tests passing:
    Executed `python3 -m pytest -o addopts="" -v tests/test_group_verb_policy.py -k "order_zero or bare_regroup"` at HEAD before implementing the write-site refusals:
    ```
    tests/test_group_verb_policy.py::test_group_plans_orchestrator_at_order_zero_permitted PASSED [ 14%]
    tests/test_group_verb_policy.py::test_rename_plans_refuses_child_at_order_zero FAILED [ 28%]
    tests/test_group_verb_policy.py::test_group_plans_kindless_plan_at_order_zero_permitted PASSED [ 42%]
    tests/test_group_verb_policy.py::test_group_plans_bare_regroup_preserves_each_plan_order PASSED [ 57%]
    tests/test_group_verb_policy.py::test_group_research_explicit_order_zero PASSED [ 71%]
    tests/test_group_verb_policy.py::test_group_plans_refuses_child_at_order_zero FAILED [ 85%]
    tests/test_group_verb_policy.py::test_group_plans_multi_plan_order_zero_with_orchestrator_first PASSED [100%]

    FAILED tests/test_group_verb_policy.py::test_rename_plans_refuses_child_at_order_zero
    >       assert rc == 2, f"Expected rc 2, got {rc}. Output:\n{out}\n{err}"
    E       AssertionError: Expected rc 2, got 0. Output:
    E         renamed .aw/records/plans/pending/20260920-probeset-02-chd002-probe-child-two.ipd.md -> .aw/records/plans/pending/20260920-oldset-00-chd002-probe-child-two.ipd.md
    E         wrote        .aw/records/plans/INDEX.json, INDEX.md (1 plans)
    E       assert 0 == 2

    FAILED tests/test_group_verb_policy.py::test_group_plans_refuses_child_at_order_zero
    >       assert rc == 2, f"Expected rc 2, got {rc}. Output:\n{out}\n{err}"
    E       AssertionError: Expected rc 2, got 0. Output:
    E         renamed .aw/records/plans/pending/20260920-probeset-01-chd001-probe-child-one.ipd.md -> .aw/records/plans/pending/20260920-newset-00-chd001-probe-child-one.ipd.md
    E         wrote        .aw/records/plans/INDEX.json, INDEX.md (1 plans)
    E       assert 0 == 2
    ```
    The tests drove `cli.main` in-process with captured stdout/stderr inside disposable git repositories created via `temp_git_repo`, ensuring imports resolve to the local worktree lane without editable install drift to the main checkout (`40fev-yan31`).
    `_run_group` was NOT reused because it hardcodes selector `zzzzzz`, accepts no `--order`, passes no `--apply`, and seeds no plans. Instead, `_seed_plan_record` was extended with `kind` and `item_dependencies`, and `_run_group_plans` and `_run_rename_plans` were used. Seeded probe plans included `- Item-Dependencies: none` per F-15.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: pasted output of `aw group plans <child> --set X --order 0 --rename --apply` and of the metadata-only form without `--rename`, each exiting 2 with the exit code measured UNPIPED, plus proof NOTHING was written (the plan file's content byte-identical, its filename unchanged, no INDEX rewrite). The refusal message pasted in full, showing it names the plan, the rule, and the override. Proof the check is PER PLAN and not on the flag: the multi-plan `--order 0` call with the orchestrator first still exits 0 and yields `-00-`/`-01-`/`-02-`. Proof PREVIEW refuses: the same call without `--apply` exits 2 and prints no `would rename` line. Proof the `Kind`-less case is untouched: a plan with no `- Kind:` line at `--order 0` still succeeds. THE PREDICATE IS THE SCHEMA'S, NOT A NEW ONE: the call site quoted, showing `ipd_schema.validate_metadata` invoked with a field map carrying the plan's own `Kind` and the RESOLVED Order, and the result FILTERED on `e.field == "Order"` rather than tested for truthiness (an unfiltered test refuses every plan, because the validator also reports unrelated missing required fields); plus confirmation by grep that no new `order < 1` or `order == 0` comparison was hand-written in `plans_refs.py`. If the executor instead extracted a predicate into `ipd_schema.py`, that is the scope change OQ-02 names: state it and show the `--scope-reason` recorded at finalize. Confirmation the refusal returns `MutationResult(2)` like the verb's existing refusals.
  - Observed evidence: Verified write-site refusals, exit code 2 unpiped, nothing written, and predicate reuse in throwaway repository:
    Measurement in throwaway repository:
    1. Clustering rename refusal:
    Command: `aw group plans chd001 --set newset --order 0 --rename --apply`
    Exit code: 2 (unpiped)
    Output: `error: plan 'chd001' (20260920-oldset-01-chd001-child-one.ipd.md): child Order must be an integer >= 1 (pass --allow-invalid-order to override)`
    Proof nothing written: `file exists at old path: True`, `file byte identical: True`, no destination file written.
    2. Metadata-only refusal:
    Command: `aw group plans ddd444 --set metaset --order 0 --apply`
    Exit code: 2 (unpiped)
    Output: `error: plan 'ddd444' (20260920-oldset-03-ddd444-child-meta.ipd.md): child Order must be an integer >= 1 (pass --allow-invalid-order to override)`
    Proof nothing written: `file byte identical: True`.
    3. Dry-run preview refusal:
    Command: `aw group plans chd003 --set prevset --order 0 --rename`
    Exit code: 2 (unpiped)
    Output: `error: plan 'chd003' (20260920-oldset-01-chd003-child-prev.ipd.md): child Order must be an integer >= 1 (pass --allow-invalid-order to override)`
    `would rename in stdout: False`.
    4. Per-plan evaluation (multi-plan with orchestrator first):
    Command: `aw group plans ggg777 eee555 fff666 --set asmset --order 0 --rename --apply`
    Exit code: 0
    Files produced: `20260920-asmset-00-ggg777-orch.ipd.md` (- Order: 0), `20260920-asmset-01-eee555-child-one.ipd.md` (- Order: 1), `20260920-asmset-02-fff666-child-two.ipd.md` (- Order: 2).
    5. Kind-less plan:
    Command: `aw group plans knd001 --set kndset --order 0 --rename --apply`
    Exit code: 0, file renamed to `20260920-kndset-00-knd001-kindless.ipd.md`.
    6. Predicate call site in `agent_workflows/plans_refs.py`:
    ```python
    def _validate_plan_order(text: str, order: int) -> Optional[str]:
        from agent_workflows import ipd_schema
        from agent_workflows.runner_shared import _read_kind

        kind = _read_kind(text)
        if kind != ipd_schema.KIND_CHILD:
            return None
        fields = {"Kind": kind, "Set": "set", "Order": str(order)}
        for err in ipd_schema.validate_metadata(fields):
            if err.field == "Order":
                return err.message
        return None
    ```
    Confirmation by grep: `grep -n "order < 1\|order == 0" agent_workflows/plans_refs.py` returned 0 matches.
    Confirmation of return shape: `run_set_assign` returns `MutationResult(2)` on error.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: pasted output of `aw rename plans <child> --order 0 --apply` exiting 2 with nothing written, exit code measured unpiped, and the message pasted. Proof it refuses through the SAME predicate as E-02 (quote both call sites). Proof `run_mv`'s other behavior is unchanged: a bare rename with no `--order` still preserves the plan's Order (`93naq-mos43`), and the date handling is untouched - show the `run_mv` diff and confirm it adds only the refusal.
  - Observed evidence: Verified aw rename plans refusal on child at order 0, unpiped rc 2, nothing written, and predicate reuse:
    Command: `aw rename plans --id chd002 --order 0 --apply`
    Exit code: 2 (unpiped)
    Output: `error: plan 'chd002' (20260920-oldset-02-chd002-rename.ipd.md): child Order must be an integer >= 1 (pass --allow-invalid-order to override)`
    Proof nothing written: `file byte identical: True`.
    Same predicate call sites:
    In `plan_set_assign`:
    ```python
    order_err = _validate_plan_order(text, order)
    if order_err:
        if allow_invalid_order:
            print(f"note: plan '{id6}' ({src.name}): overridden rule: {order_err}")
        else:
            return None, f"plan '{id6}' ({src.name}): {order_err} (pass --allow-invalid-order to override)"
    ```
    In `run_mv`:
    ```python
    allow_invalid_order = bool(getattr(args, "allow_invalid_order", False))
    order_err = _validate_plan_order(text, order)
    if order_err:
        if allow_invalid_order:
            print(f"note: plan '{id6}' ({src.name}): overridden rule: {order_err}")
        else:
            print(f"error: plan '{id6}' ({src.name}): {order_err} (pass --allow-invalid-order to override)")
            return MutationResult(2)
    ```
    Diff of `run_mv` in `agent_workflows/plans_refs.py` shows only the refusal and `--allow-invalid-order` handling added; date resolution (`_preserved_date`), order preservation tiers (`om` then `_CLUSTERED_RE`), and `apply_renames` remain byte-identical.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: pasted output of the refused call WITH `--allow-invalid-order`, showing it succeeds, printing the note that names the plan and the overridden rule; then `aw ipd lint` on the result asserting the presence of `IPD-M104` specifically (not a clean exit, which a probe file can never produce - review confirmed a probe plan emits `IPD-H202` structural codes beside the `M104`, so an exit-0 assertion is unsatisfiable). Pasted test output for the declared-versus-accepted subset assertion on BOTH the `rename` and `group` declarations, plus `tests/test_command_surface_declarations.py` passing with zero undeclared leaves. The new `--order` help text and the new flag's help text quoted, showing the kind-conditionality and the `IPD-M104` warning.
  STATE WHERE YOU REGISTERED THE FLAG AND WHICH VERBS NOW ACCEPT IT (F-13). Paste the per-verb parse result for all SIX verbs in the shared loop (`check`, `find`, `search`, `index`, `rename`, `group`), and say whether you gated the registration on `_verb in ("rename", "group")` or registered it loop-wide; either is defensible, an UNSTATED choice is not. Confirm the flag is declared on the `rename` and `group` declarations and NOT on the four read verbs, and paste `set(decl.legacy_flags) - accepted` as `set()` for both. Also confirm, rather than edit, that both declarations already carry `exit_contract=(0, 2)` so the refusal needed no contract change.
  IF E-04 WAS DROPPED (F-14's fallback), say so here and show that the refusal message says "fix the Order" instead of naming a flag, and that no undeclared flag was left in the parser. A dropped E-04 is a legitimate outcome of review or maintainer input; a half-done one is not.
  - Observed evidence: Verified --allow-invalid-order override produces IPD-M104 lint error, flag registration, and help text:
    1. Override call with `--allow-invalid-order`:
    Command: `aw group plans chd005 --set overrideset --order 0 --rename --apply --allow-invalid-order`
    Exit code: 0
    Output:
    ```
    note: plan 'chd005' (20260920-oldset-01-chd005-override.ipd.md): overridden rule: child Order must be an integer >= 1
    renamed .aw/records/plans/pending/20260920-oldset-01-chd005-override.ipd.md -> .aw/records/plans/pending/20260920-overrideset-00-chd005-override.ipd.md
    wrote        .aw/records/plans/INDEX.json, INDEX.md (9 plans)
    ```
    Lint on result confirms `IPD-M104`:
    `IPD-M104: Order: child Order must be an integer >= 1`
    2. Flag registration and per-verb acceptance (F-13):
    The flag was gated in `agent_workflows/cli.py` on `if _verb in ("rename", "group"):` within the shared noun-verb parser loop.
    Per-verb parse check across all six verbs:
    ```
      check: False
      find: False
      search: False
      index: False
      rename: True
      group: True
    ```
    Declared-versus-accepted subset assertions:
    ```
    decl.legacy_flags - accepted for rename: set()
    decl.legacy_flags - accepted for group: set()
    ```
    `tests/test_command_surface_declarations.py`: `1 passed in 6.83s` (zero undeclared leaves).
    Both declarations confirm `exit_contract=(0, 2)`.
    3. Help texts quoted:
    `--order`: `"Order NN (rename/group). Omit it to PRESERVE each artifact's existing Order; give it to renumber the named artifacts sequentially from NN (for plans, Order 0 is refused for a Kind: child; an orchestrator at 0 is permitted)."`
    `--allow-invalid-order`: `"rename/group: allow assigning Order 0 to a Kind: child plan, overriding the schema rule; result will fail aw ipd lint with IPD-M104."`
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: the BARE `python3 -m pytest` summary line from BEFORE and from AFTER, both pasted verbatim, with the delta stated and shown EMPTY (and the flags used stated as none). `git diff --stat` over `agent_workflows/research_refs.py` and `agent_workflows/artifact_rename.py`, both pasted and empty. Pasted evidence that a bare regroup with no `--order` still preserves each plan's own Order on BOTH branches, since `23tub-baq26`'s own regression file no longer exists (F-12). `git status --porcelain .aw/records/plans/` pasted, showing no rename beyond this plan's own file and no committed INDEX churn. The backlog id of the filed orchestrator-mirror item (F-11) with its measurement. `aw sanitize --agent` output, clean.
  - Observed evidence: Bare pytest ran before and after (+12 passed, 0 failures, empty delta); sibling backends byte-unchanged; clean leak scan:
    1. Bare pytest runs:
    BEFORE: `3967 passed, 2 skipped, 3 warnings in 186.36s (0:03:06)`
    AFTER:  `3979 passed, 2 skipped, 3 warnings in 229.98s (0:03:49)`
    Delta: +12 passed (the 12 new test cases in `tests/test_group_verb_policy.py`), 0 failures; delta is empty.
    2. Sibling backends check:
    `git diff --stat agent_workflows/research_refs.py agent_workflows/artifact_rename.py`: (empty, 0 lines changed).
    3. Order preservation verification:
    `tests/test_group_verb_policy.py::test_group_plans_bare_regroup_preserves_each_plan_order` passed, verifying both clustering rename and metadata-only branches preserve plan orders without clobbering to 0.
    4. Records plans status:
    `git status --porcelain .aw/records/plans/`:
    ` M .aw/records/plans/pending/20260929-refusechildat0-01-28hes-wot14-refuse-a-kind-child-at-order-0-in-aw-group-and-aw-rename-by.ipd.md`
    (no real plans renamed, no INDEX churn committed).
    5. Filed orchestrator-mirror item:
    `38mub-kug35` filed at `.aw/records/backlog/graduated/20260929-orchnonzeroord-01-38mub-kug35-orchestrator-nonzero-order-unguarded.backlog.md`.
    6. Leak sanitizer:
    `aw sanitize --agent` exit 0, `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["leak-scan"],"next":null}`.
  - Result: pass

## Approval and execution gate

This plan is `reviewed`. `/plan-review` ran on 2026-09-29 and wrote `- Readiness: go-pending-approval`, which is that workflow's own attested output and does NOT mean approved. Explicit human approval is still required before execution; an agent may record that approval only with `aw ipd set approved <path> --by-human --message ...`. No other role may write the `- Readiness:` field.

EXECUTION CONTRACT. Commit only the paths this plan declares, through `aw commit <plan> -- <paths>`; never `git add -A`, never `-a`, never push, never `--no-verify`, and never create a tag or release. This is a shared checkout: do not revert, stage, or clean another party's uncommitted work, verify the staged set with `git diff --cached --name-only` before every commit, re-verify after any failed raw commit (a rejected hook can restore a co-worker's path into the index), and unstage anything that is not yours with `git restore --staged <path>`, never with a bare `git reset` or `git stash`. Do not mutate any real plan under `.aw/records/plans/` as a test; use throwaway repos and fixtures. Do not commit regenerated `INDEX.json`/`INDEX.md`. PASTE THE ACTUAL RUNNER OUTPUT for every `V-*`; a claimed count is not a count.

THE SCOPE FENCE IS A DECLARATION, NOT A STOP SIGN. If the work genuinely requires a path outside the four declared, MAKE the edit and JUSTIFY it to `aw ipd finalize` with a `--scope-reason` (and acknowledge any declared-but-unmodified path with a `--scope-ack`); do not halt over a scope question. The one such path this plan anticipates is `agent_workflows/ipd_schema.py`, which OQ-02 resolves as NOT needing an edit; if you conclude otherwise, that is the scope change OQ-02 names and it is to be made and justified, not silently absorbed and not a reason to stop. DO stop and report for a genuinely unsafe condition: another party editing one of the four declared paths concurrently in a way you cannot safely combine, or a symbol this plan cites (`plan_set_assign`, `run_mv`, `validate_metadata`, `runner_shared._read_kind`) being absent at execution HEAD.

POST-GATE LIFECYCLE MOVE. Do not claim done or move this plan to `.aw/records/plans/executed/` until `aw ipd lint --phase pre-transition` reports conforming AND every `V-*` above carries pasted, concrete evidence. The terminal transition is the TOOLED one (`aw ipd begin` / `aw ipd finalize`), never a hand edit of `- Status:` and never a hand `git mv`. OWNERSHIP IS CONDITIONAL: `aw ipd begin` may refuse with `AW-LIFECYCLE-ROLE-001` when a managed runner owns the transition; if so, record that, leave the plan in `pending/` with its evidence, and let the runner finalize. Only outside a managed lane does the executor run the transition itself.

READ F-13, F-14 AND F-15 BEFORE WRITING ANY CODE; each is a trap review measured and none is visible from the E-items alone. F-13: the parser loop E-04 writes into covers SIX verbs, so decide and STATE which accept the new flag, and declare it on `rename`/`group` only. F-14: `--allow-invalid-order` is the one thing this plan adds beyond its item's acceptance criteria, so if the maintainer prefers strict fidelity, drop E-04 WHOLE rather than shipping an accepted-but-undeclared flag. F-15: a minimal seeded fixture without `- Item-Dependencies:` makes `aw check plans` exit 1 for an unrelated reason, which will read as your own regression.

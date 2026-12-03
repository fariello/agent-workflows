---
id: xvi55d
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/xvi55d.jsonl; use `aw show xvi55d`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Refuse an orchestrator at a nonzero Order in aw group and aw rename, the IPD-M104 mirror consulted at the same write sites

## Concern

THE SAME TWO MUTATING VERBS THAT WRITE A FORBIDDEN CHILD ORDER ALSO WRITE A FORBIDDEN ORCHESTRATOR ORDER, AND `ipd_schema` CARRIES BOTH HALVES OF ONE RULE. `ipd_schema.validate_metadata` emits `MetaError("Order", "orchestrator Order must be 0")` when `kind == KIND_ORCHESTRATOR and order_val != 0`, immediately beside its twin `MetaError("Order", "child Order must be an integer >= 1")`; `ipd_lint.check_metadata` routes both to `IPD-M104`. `ipd_authoring.run_scaffold` refuses BOTH halves at its own write site. `plans_refs.plan_set_assign` (`aw group plans`) and `plans_refs.run_mv` (`aw rename plans`) consult NEITHER half. Plan `qhcojn` (approved, from backlog `r30nnz`) closes the CHILD half at both of those sites and names this mirror as its OQ-01, deferring it to this item's carrier.
RE-REPRODUCED AT HEAD `ee1f2eff2`, IN A THROWAWAY GIT REPO, DRIVING THE REAL CLI WITH `PYTHONPATH` PINNED TO THIS LANE, not read off the backlog item. The pin is load-bearing: `ccbe60` records that the editable install resolves `agent_workflows` to the MAIN checkout, so a bare `-m agent_workflows` from a lane measures the wrong source; the pinned import was confirmed to resolve into this worktree before any measurement was taken.
SIX MEASUREMENTS, AND THREE OF THEM ARE NEW FACTS THE BACKLOG ITEM DOES NOT CONTAIN. (1) THE ITEM'S OWN CASE REPRODUCES: `aw group plans hhh888 --set orchset --order 5 --rename --apply` on a seeded `- Kind: orchestrator` at Order 0 exits 0 with no warning, renames to `20260920-orchset-05-hhh888-orch.ipd.md`, writes `- Order: 5`, and the result then fails `aw ipd lint` with exit 1 and `! IPD-M104: Order: orchestrator Order must be 0`. (2) `aw rename plans` DOES IT TOO, which the item asserts by analogy and never measures: `aw rename plans --id hhh888 --order 7 --apply` renamed `-00-` to `-07-` and wrote `- Order: 7`, exit 0. (3) THE METADATA-ONLY BRANCH DOES IT AND IS WORSE: `aw group plans hhh888 --set metaset --order 6 --apply` (no `--rename`) wrote `- Order: 6` while the filename kept `-00-`, so the file contradicts its own name. (4) PREVIEW ADVERTISES IT: the same call without `--apply` printed `--- would rename 20260920-probeset-00-hhh888-orch.ipd.md -> 20260920-pv-05-hhh888-orch.ipd.md ---` and exited 0. (5) `aw ipd scaffold --kind orchestrator --title ... --set sc --order 5` refuses with `error: orchestrator Order must be 0`, exit 2, nothing written. Same rule, same repository, opposite answer depending on the verb. (6) THE SWEEP SEES IT AND DOES NOT GATE: with the invalid orchestrator on disk, `aw check plans` printed `✓ CONFORMS  3 plans checked` and EXITED 0, while its `--json` carries `check.ipd-lint-diagnostic` whose detail begins `11 lint diagnostic(s) at the 'author' checkpoint: IPD-M104 Order: orchestrator Order must be 0` at `"severity": "info"`. So the item's closing claim is confirmed verbatim for the orchestrator half: visible, not refused.
AND THE ACCIDENTAL PATH IS NOT AS NARROW AS THE ITEM BELIEVES, WHICH IS THE MOST IMPORTANT NEW FACT HERE. The item's severity paragraph rests on "an operator must type an explicit nonzero `--order` at an orchestrator". Measured false twice. FIRST, A MULTI-PLAN `--order 0` WITH THE ORCHESTRATOR NAMED SECOND SILENTLY INVALIDATES BOTH PLANS: `aw group plans ccc333 hhh888 --set misorder --order 0 --rename --apply` exits 0 and produces a `Kind: child` at `- Order: 0` AND a `Kind: orchestrator` at `- Order: 1`, because `plan_set_assign` computes `order = start_order + i` by ARGUMENT POSITION and nothing consults either plan's `Kind`. That is one typo away from the documented Set-assembly call the item itself blesses, and `--order 1` with the orchestrator first is the same shape (orchestrator lands at 1). SECOND, A BARE REGROUP WITH NO `--order` AT ALL CAN WRITE IT: `_preserved_order` falls back to the filename's `NN` when no `- Order:` line is present, so an orchestrator with no `- Order:` line under a `-05-` name was regrouped by `aw group plans rrr222 --set bareinj --rename --apply`, exit 0, and had `- Order: 5` WRITTEN INTO IT where no Order line existed before. `e3hzyc`'s preservation guarantee is doing exactly what it promises; it preserves an order that was never valid.
THE SEVERITY VERDICT STILL HOLDS, AND IS RE-DERIVED RATHER THAN INHERITED. This remains `followup`, not `bug`, under AGENTS.md's stated test (user-perceptible impact): no user waits on it, no command returns a wrong answer, and the corpus is CLEAN, measured over all 1136 `.ipd.md` files in `.aw/records/plans/**` - 73 carry `- Kind: orchestrator`, ZERO of those carry a nonzero `- Order:`, ZERO have a nonzero filename `NN`, and ZERO lack an `- Order:` line. So nothing in the tree needs repair and this refusal is purely preventive. What the two new accidental paths change is the PRIORITY ARGUMENT, not the work-kind: the item filed this believing only a deliberate typo could reach it, and a positional off-by-one in the blessed multi-plan call is a likelier author error than that.

## Scope

Make `aw group plans` and `aw rename plans` REFUSE (exit 2, nothing written, in preview as well as apply) when a named plan's own front matter says `- Kind: orchestrator` AND its RESOLVED Order is not 0, naming the plan, the rule, and the override in the message. THE DELIVERABLE IS ONE PREDICATE SERVING BOTH HALVES OF ONE RULE, NOT A SECOND PREDICATE AND NOT, AS THE BACKLOG ITEM GUESSES, "one more clause". `qhcojn`'s OQ-02 resolves its predicate to "call `ipd_schema.validate_metadata` with a minimal field map carrying the plan's own `Kind` and the RESOLVED Order, and look for an `Order` `MetaError`", and that formulation ALREADY RETURNS the orchestrator message with no new comparison (measured: `kind=orchestrator order=5 -> 'orchestrator Order must be 0'`). So the code change is bounded by what `qhcojn` actually lands and may be NOTHING: if that predicate went in kind-agnostically, the orchestrator half already refuses and this plan VERIFIES it and supplies the missing regression and guard tests; if it was narrowed to `Kind: child`, the change is REMOVING that narrowing. Either way the TESTS are the irreducible deliverable, the `--allow-invalid-order` escape hatch is reused unchanged, and the weight goes on the FOUR cases that decide correctness: the multi-plan positional case, the `Kind`-less silence, the bare-regroup filename-fallback path, and the repair direction (`--order 0` on an already-invalid orchestrator must keep working). EXCLUDES: changing `ipd_schema`/`ipd_lint` or their message text; changing `IPD-M104`'s `info` severity in `aw check` (`qhcojn` defers it and declines a carrier, and raising it would change the verdict of every `aw check` run); the negative-`--order` corruption measured here (F-09, filed, not fixed); `research_refs`/`artifact_rename` (no `Kind` field in those trees); any sweep or repair of an existing plan (measured: zero need it); and re-litigating whether `--allow-invalid-order` should exist (`qhcojn` decided it).

## Goal

Close the orchestrator half of `IPD-M104` at the two write sites that can write it, so `aw group plans` and `aw rename plans` refuse the state `aw ipd scaffold` already refuses and `ipd_schema` already forbids, finishing the single kind-conditional Order rule that `qhcojn` half-closed.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: pin the gap and the cases that must keep working

- [x] E-01 READ `qhcojn`'s LANDED CODE FIRST, THEN WRITE THE FAILING AND GUARD TESTS. This plan's shape depends on a fact that is not knowable until `qhcojn` has executed: whether its predicate narrows to `Kind: child` or whether it reuses `ipd_schema`'s verdict wholesale. OPEN `plans_refs.py` AND CLASSIFY IT before writing anything, and RECORD WHICH of the two you found, because the remaining work differs.
  RESOLVED AT REVIEW (HEAD `bf28748b8`, `qhcojn` now in `executed/`): IT IS CASE B. `qhcojn` landed `plans_refs._validate_plan_order(text, order)`, called from BOTH `plan_set_assign` (after the order is resolved, above the `if rename:` split) and `run_mv`, and it narrows with `if kind != ipd_schema.KIND_CHILD: return None` (docstring: "orchestrator-at-nonzero is deferred to backlog oev4h7"). The executor must still QUOTE it at execution HEAD and confirm it has not changed; if it has, re-classify and say so.
  CASE A, THE PREDICATE IS ALREADY KIND-AGNOSTIC (it calls `ipd_schema.validate_metadata` with the plan's own `Kind` and the resolved Order and refuses on any `Order` `MetaError`, exactly as `qhcojn` OQ-02 prescribes). Then the orchestrator half MAY ALREADY REFUSE and this plan's E-02 collapses to a verification plus tests. MEASURED PROOF THAT THIS IS LIKELY: driving that exact predicate shape against this lane's `ipd_schema` returns `'orchestrator Order must be 0'` for `kind=orchestrator, order=5` and `None` for `kind=orchestrator, order=0`, `kind=child, order=1`, and every `Kind`-absent map. DO NOT CELEBRATE AND STOP: the guard tests in this E-item are still owed, and so is the message content (the refusal must name the plan, the rule, and the override), which a kind-agnostic predicate does not automatically get right.
  CASE B, THE PREDICATE NARROWS TO `Kind: child` (for example `if kind == KIND_CHILD and ...`, or a filter that only looks for the child message). Then E-02 WIDENS it by REMOVING the narrowing, not by adding a second branch.
  WRITE THE TESTS IN `tests/test_group_verb_policy.py`, which already seeds plan records and drives both verbs in-process. REUSE ITS EXISTING HELPERS AS THEY NOW STAND: `qhcojn` already extended them, so `_seed_plan_record(repo_dir, filename, id6, *, set_line, order, date_line, disposition, kind=None, item_dependencies=None)` ALREADY emits `- Kind:` and `- Item-Dependencies:` lines, and `_run_group_plans`/`_run_rename_plans` ALREADY accept `allow_invalid_order`. NO HELPER EDIT IS NEEDED; do not re-extend them.
  `qhcojn` ALSO ALREADY SHIPPED THREE OF THE FIVE GUARDS BELOW, in that file: (a) `test_group_plans_orchestrator_at_order_zero_permitted`, (c) `test_group_plans_multi_plan_order_zero_with_orchestrator_first`, and the child-only form of (d) `test_group_plans_bare_regroup_preserves_each_plan_order`. Its `test_group_plans_kindless_plan_at_order_zero_permitted` covers a Kind-less plan at Order ZERO, not at a nonzero order. So do NOT duplicate those; RUN them by node id as guards, and ADD only what is missing: the two refusal pins, guard (b) at a NONZERO order, an ORCHESTRATOR variant of (d), guard (e), the positional case, preview, the metadata-only branch, and the override arm for an orchestrator (see E-02). Do NOT reuse `_run_group` (the setid-policy helper): it hardcodes the selector `zzzzzz` and passes no `--apply`.
  NOTE THE HELPERS CALL `cli.main` IN-PROCESS, which sidesteps `ccbe60` entirely; if you add any subprocess, pin `PYTHONPATH` to the tree under test.
  THE TWO MUST-FAIL CASES: `aw group plans <orch> --set X --order 5 --rename --apply` and `aw rename plans --id <orch> --order 7 --apply`, each on a seeded `- Kind: orchestrator`. Both exit 0 at this plan's HEAD and write a nonzero `- Order:`. If Case A obtains they may ALREADY exit 2, in which case say so and keep them as regression pins rather than pretending they failed.
  THE FIVE MUST-NOT-BREAK CASES, each measured working and each a distinct way a careless widening breaks something: (a) an ORCHESTRATOR regrouped with `--order 0` (the single legitimate orchestrator order); (b) a plan with NO `- Kind:` line regrouped to a NONZERO order, which must still succeed, because `validate_metadata` reads `kind = fields.get("Kind")` with no default and 102 plans in this tree carry no such line; (c) the MULTI-PLAN Set-assembly call `aw group plans <orch> <child> <child> --set X --order 0 --rename --apply`, orchestrator FIRST, which must still yield `-00-`/`-01-`/`-02-` and exit 0; (d) a BARE regroup with no `--order` on a VALID orchestrator at 0, which must still preserve `- Order: 0`; and (e) THE REPAIR DIRECTION, `aw rename plans --id <orch> --order 0 --apply` on an orchestrator that is ALREADY at a nonzero Order, which must SUCCEED, because it is the only tooled way to fix one and a refusal that blocks it makes the invalid state permanent.
  - Depends on: none
  - Expected outcome: `qhcojn`'s landed predicate quoted and classified (Case B expected) in writing; the existing `qhcojn` guards run by node id and passing; the missing refusal and guard tests added to the same file, with pre-change behavior captured and pasted (the refusal pins FAIL pre-change under Case B).
  - Execution state: performed

### Task group 2: widen the predicate to the whole rule

- [x] E-02 MAKE BOTH VERBS REFUSE AN ORCHESTRATOR AT A NONZERO RESOLVED ORDER, THROUGH `qhcojn`'s SINGLE PREDICATE. Under Case A, verify the refusal already fires and fix only the message if it does not name the plan, the rule, and the override. Under Case B, REMOVE the `Kind: child` narrowing so the predicate refuses on ANY `Order` `MetaError` the schema returns; do NOT add a parallel `if kind == KIND_ORCHESTRATOR and order != 0` branch, which is the third spelling this whole line of work exists to prevent (`ipd_authoring.run_scaffold` already re-spells the child half as `child Order must be >= 1` against the schema's `child Order must be an integer >= 1`, and those two have already diverged; the orchestrator half is still byte-identical in both places and must stay that way).
  EVALUATE THE RESOLVED ORDER, PER PLAN, NEVER THE FLAG. In `plan_set_assign` the order is resolved as `order = (start_order + i) if start_order is not None else _preserved_order(src.name, text)` ABOVE the `if rename:` split, so one check there covers the clustering branch AND the metadata-only branch. THE POSITIONAL CASE IS WHY THIS MATTERS MORE FOR ORCHESTRATORS THAN IT DID FOR CHILDREN: measured, `aw group plans <child> <orch> --set X --order 0 --rename --apply` gives the orchestrator `start_order + 1 = 1`, so the orchestrator is invalidated by its ARGUMENT POSITION while the flag value is the blessed `0`. A refusal keyed on the flag sees nothing wrong here.
  `run_mv` IS A SEPARATE WRITE SITE AND THE `plan_set_assign` CHECK CANNOT REACH IT. It resolves its own order (explicit `--order`, else front-matter `- Order:`, else the filename's `NN`, else 0) and builds its own `RenamePlan`. It must call the SAME predicate.
  REQUIRE `- Kind:` TO BE PRESENT AND EQUAL TO `orchestrator`; absence must stay SILENT. Measured: a minimal field map with no `Kind` key yields no `Order` error at Order 0, 1, or 5, and a seeded `Kind`-less plan regrouped to a nonzero order lints with `IPD-M101: Kind: required field missing` and NO `M104`. Use the shared reader `runner_shared._read_kind`, which returns None when absent and is documented as "the RELIABLE signal for 'is this an orchestrator' - NOT the Order number"; `qhcojn` already uses it, so prefer its call site over a new one.
  DO NOT BREAK THE REPAIR DIRECTION. `--order 0` on an orchestrator must always be permitted, including when the plan is currently invalid; it is the only tooled route back to a valid state (measured working: an orchestrator at `- Order: 5` was repaired to `-00-`/`- Order: 0` by `aw rename plans --id qqq111 --order 0 --apply`). A predicate that evaluates the TARGET order rather than the CURRENT one gets this right automatically; state that it does.
  REFUSE BEFORE ANYTHING IS WRITTEN, returning `MutationResult(2)` like the verb's existing refusals (empty selector, over-long setid, `plan_set_assign` error), and reaching `apply_renames` never. Do not change the `MutationResult` shape: the noun-verb router consumes it to place the self-commit offer once, and `research_refs` and `artifact_rename` both import the type from `plans_refs`.
  THE MESSAGE MUST NAME THE PLAN, THE RULE, AND THE OVERRIDE, the same contract `qhcojn` adopted from `r30nnz`'s third acceptance criterion. With a multi-plan call an operator who is told only "an orchestrator may not be at a nonzero Order" cannot tell WHICH of three plans tripped it.
  REUSE `--allow-invalid-order` AND DECLARE NOTHING NEW ON THE COMMAND SURFACE. Measured at review with the narrowing removed (in-process, monkeypatched, no source edit): the override then lets an orchestrator through as well (`aw rename plans --id <orch> --order 7 --apply --allow-invalid-order` exit 0, wrote `-07-`), so its CURRENT help text, "allow assigning Order 0 to a Kind: child plan", and the `--order` help sentence "(for plans, Order 0 is refused for a Kind: child; an orchestrator at 0 is permitted)" in `cli.py` both become FALSE BY OMISSION once this lands. UPDATE BOTH help strings in `cli.py` to state the whole rule (child must be >= 1, orchestrator must be 0), and update the `_validate_plan_order` and `plan_set_assign` docstrings and the `run_mv` comment, which say the orchestrator half is "deferred to backlog oev4h7" / "An orchestrator at Order 0 is permitted"; `cli.py` is therefore ADDED to `- Scope-Paths:`. Add a test that `--allow-invalid-order` overrides the orchestrator refusal too (prints the `note: ... overridden rule:` line and writes). `qhcojn` adds that flag and declares it on the `rename` and `group` `CommandDeclaration` entries in `command_surface.py`; widening the predicate changes no flag NAME, so `command_surface.py` stays ABSENT from `Scope-Paths`. (Measured at review: `qhcojn` did NOT drop its E-04; the flag exists in `cli.py` and on both `rename` and `group` declarations in `command_surface.py`.) IF YOU FIND `qhcojn` DROPPED E-04 (its own F-14 names "drop E-04 whole" as a legitimate review outcome), then there is no override to name: say so, and make the message say "fix the Order" instead. Do NOT introduce the flag yourself in that case, because that would resurrect a decision review deliberately made.
  - Depends on: E-01
  - Expected outcome: both verbs exit 2 and write nothing for a `Kind: orchestrator` at a nonzero resolved order, on both `plan_set_assign` branches and in preview; `--order 0`, the `Kind`-less case, the orchestrator-first multi-plan call, and the repair direction all still succeed; exactly one predicate serves both Order halves and both verbs.
  - Execution state: performed

### Task group 3: prove it, including what must not move

- [x] E-03 PROVE THE REFUSAL IS PREVENTIVE AND NOT RETROACTIVE, by re-measuring the corpus at execution HEAD rather than trusting this plan's census. Authored census over `.aw/records/plans/**/*.ipd.md`: 1136 files, 73 carrying `- Kind: orchestrator`, ZERO of those with a nonzero `- Order:`, ZERO with a nonzero filename `NN`, ZERO lacking an `- Order:` line, and ZERO plans carrying both `- Kind: child` and `- Order: 0`. The tree is a SHARED CHECKOUT and 196 plans are pending as this is authored, so these counts move; RE-RUN the scan and paste the numbers. IF A VIOLATING PLAN EXISTS AT EXECUTION HEAD, REPORT IT AND DO NOT REPAIR IT: regrouping another party's plan in a shared checkout is exactly what the execution contract forbids, and a `--order 0` repair would rewrite a file this plan does not own.
  PARSE THE FILENAME WITH `artifact_naming.parse_uniform_permissive`, NOT A HAND-ROLLED REGEX, when you read the `NN` facet. Authoring hit this: a hand-written `^\d{8}-(.+)-(\d+)-` pattern is GREEDY over the setid and reported four false positives (`20260825-agentadhere-01-gfokao-...` and three like it) before the canonical parser returned zero. The package's own parser is the single authority for the grammar and is what every production call site uses.
  DO NOT TREAT A CLEAN CORPUS AS A REASON TO SKIP ANY GUARD TEST. The five must-not-break cases in E-01 are about what the verbs DO, not about what the tree currently contains.
  - Depends on: E-02
  - Expected outcome: a re-measured census pasted, showing whether any plan on disk would now be refused, with any violator reported and left untouched.
  - Execution state: performed

- [x] E-04 PROVE NOTHING ELSE MOVED. RUN THE SUITE BARE (`python3 -m pytest`) BEFORE AND AFTER AND JUDGE ON THE DELTA, never on an absolute count. Add no flags: `pyproject.toml` `addopts` already supplies `-q -n auto --dist=worksteal -m 'not slow and not livecorpus'`; `-n0` makes this suite several times slower, a second `-q` suppresses the very summary line this plan requires you to paste, and `-p no:randomly` disables the order randomization that surfaces order-dependence. Paste both summary lines; the criterion is AFTER minus BEFORE is EMPTY. Do not fix a pre-existing failure, and if one appears in both runs say so with the evidence for calling it environmental.
  PROVE THE SIBLING BACKENDS ARE BYTE-UNCHANGED: `git diff --stat` over `agent_workflows/research_refs.py` and `agent_workflows/artifact_rename.py`, both empty. Both import `MutationResult` from `plans_refs`, so a changed return shape would break them silently, and neither tree's records carry a `- Kind:` field, so neither has an equivalent rule to port. Do NOT extract a cross-backend helper.
  PROVE `qhcojn`'s CHILD REFUSAL STILL FIRES. Widening a predicate is the one change that can silently break the narrower case it grew from: `aw group plans <child> --set X --order 0 --rename --apply` and `aw rename plans --id <child> --order 0 --apply` must both still exit 2. If `qhcojn`'s own tests cover this, run them BY NODE ID and paste the result rather than asserting coverage exists.
  PROVE PRESERVATION SURVIVES: a bare regroup with no `--order` on a VALID plan still writes that plan's own Order on both branches (`e3hzyc`'s guarantee, whose original regression file `tests/test_awnaming_grammar_and_producers.py` was deleted wholesale in commit `19313eed`, so the only pins are in `tests/test_group_verb_policy.py`).
  DO NOT MUTATE ANY REAL PLAN AS A TEST: fixtures and `tmp_path` repos only. Prove it with `git status --porcelain .aw/records/plans/` showing no rename beyond this plan's own file, and commit no regenerated `INDEX.json`/`INDEX.md` (generated output no `aw` verb commits). Measure exit codes UNPIPED (`cmd >/dev/null 2>&1; echo $?`) and run `aw sanitize --agent` clean.
  - Depends on: E-03
  - Expected outcome: empty bare-suite delta with both summary lines pasted; both sibling backends byte-unchanged; `qhcojn`'s child refusal and `e3hzyc`'s preservation both still pinned; no real plan mutated; sanitizer clean.
  - Execution state: performed

## Project conventions discovered (Step 0)

Every claim was measured at HEAD `ee1f2eff2` by running the real CLI in a throwaway git repo with `PYTHONPATH` pinned to this lane (import path confirmed to resolve into this worktree first). Cite by SYMBOL; any offset is appended to a symbol and is not load-bearing.

- ONE RULE, TWO HALVES, ONE OWNER. `ipd_schema.validate_metadata` emits `MetaError("Order", "orchestrator Order must be 0")` when `kind == KIND_ORCHESTRATOR and order_val != 0`, on the line immediately before its twin `MetaError("Order", "child Order must be an integer >= 1")` for `kind == KIND_CHILD and order_val < 1`. `ipd_lint.check_metadata` routes both to `C_META_FIELD` (`IPD-M104`). Consult this; do not re-spell it.
- THE RULE IS SILENT WHEN `Kind` IS ABSENT, AND THAT SILENCE IS LOAD-BEARING. `validate_metadata` reads `kind = fields.get("Kind")` with no default, so a plan with no `- Kind:` line gets NEITHER Order error. Measured over `.aw/records/plans/**/*.ipd.md`: 102 plans carry no `- Kind:` line (100 `executed/`, 2 `not-executed/`). Note `ipd_lint._kind` DOES default to `KIND_CHILD`, but only for heading selection, never for the Order rule; do not borrow that default.
- `qhcojn`'s OQ-02 PREDICATE ALREADY ANSWERS THE ORCHESTRATOR HALF. Driving its prescribed shape (`[e for e in validate_metadata({'Kind': k, 'Set': 'x', 'Order': str(n)}) if e.field == 'Order']`) against this lane returns `'orchestrator Order must be 0'` for `orchestrator`/5 and `orchestrator`/1, and `None` for `orchestrator`/0, `child`/1, `child`/5, and every `Kind`-absent map at 0, 1 and 5. THE `e.field == "Order"` FILTER IS MANDATORY: an unfiltered map carries 6-7 unrelated `required field missing` errors, so testing the list's truthiness refuses every plan.
- `aw group plans` RESOLVES ITS ORDER ONCE, ABOVE THE `rename` SPLIT. `plans_refs.plan_set_assign` computes `order = (start_order + i) if start_order is not None else _preserved_order(src.name, text)` and feeds BOTH the clustering `RenamePlan` and the metadata-only `RenamePlan(src, src, id6, order=order)`. One check there covers both branches.
- THE `start_order + i` ARITHMETIC IS POSITIONAL, WHICH IS THE REAL ACCIDENTAL PATH. Measured: `aw group plans ccc333 hhh888 --set misorder --order 0 --rename --apply` (child first, orchestrator second) exits 0 and yields `20260920-misorder-00-ccc333-childtwo.ipd.md` at `- Order: 0` AND `20260920-misorder-01-hhh888-orch.ipd.md` at `- Order: 1`, i.e. BOTH halves of `IPD-M104` violated by one call whose flag value is the blessed `0`. Also measured: `--order 1` with the orchestrator FIRST puts the orchestrator at 1.
- `_preserved_order`'s FILENAME FALLBACK CAN WRITE AN INVALID ORDER WITH NO FLAG AT ALL. `_preserved_order(name, text)` returns the front-matter `- Order:`, else the filename's `NN`, else 0. Measured: an orchestrator with NO `- Order:` line under a `-05-` filename, regrouped by a bare `aw group plans rrr222 --set bareinj --rename --apply`, exited 0 and had `- Order: 5` WRITTEN INTO IT. The corpus has zero such plans today, so this is a latent path rather than a live one.
- `aw rename plans` IS A SEPARATE WRITE SITE WITH ITS OWN RESOLUTION. `plans_refs.run_mv` resolves explicit `--order`, else front-matter `- Order:`, else the filename's `NN`, else 0, and builds its own `RenamePlan` without calling `plan_set_assign`. Measured writing the invalid state: `aw rename plans --id hhh888 --order 7 --apply` produced `-07-` and `- Order: 7` on a `Kind: orchestrator`, exit 0.
- THE REPAIR DIRECTION WORKS AND MUST KEEP WORKING. Measured: an orchestrator seeded at `- Order: 5` under a `-05-` name was repaired by `aw rename plans --id qqq111 --order 0 --apply` to `-00-` with `- Order: 0`, exit 0. This is the only tooled route out of the invalid state.
- A THIRD VERB ALREADY REFUSES BOTH HALVES. `ipd_authoring.run_scaffold` exits 2 with `error: orchestrator Order must be 0` (measured) and `error: child Order must be >= 1` (measured). The ORCHESTRATOR string is BYTE-IDENTICAL to the schema's; the CHILD string is NOT (`>= 1` versus `an integer >= 1`). So the divergence this line of work guards against has already happened once, on the other half.
- THE SWEEP SEES IT AND DOES NOT GATE ON IT. With the invalid orchestrator on disk, `aw check plans` printed `✓ CONFORMS  3 plans checked` and exited 0; `--json` carries `check.ipd-lint-diagnostic` at `"severity": "info"` whose detail begins `11 lint diagnostic(s) at the 'author' checkpoint: IPD-M104 Order: orchestrator Order must be 0`. The per-file `aw ipd lint` is the only surface that refuses, and an operator has no reason to run it after a successful regroup.
- THE CORPUS IS CLEAN, SO THIS IS PREVENTIVE. Over 1136 `.ipd.md` files: 73 carry `- Kind: orchestrator`; of those, ZERO have a nonzero `- Order:`, ZERO have a nonzero filename `NN`, and ZERO lack an `- Order:` line. ZERO plans carry both `- Kind: child` and `- Order: 0`. Re-measure at execution HEAD; 195 plans are pending in a shared checkout.
- THE REFUSAL MUST RETURN `MutationResult(2)`. `run_set_assign` already returns that for an empty selector, an over-long setid, and a `plan_set_assign` error. `MutationResult`'s docstring records that the self-commit offer is placed ONCE at the dispatch site, "never inside a shared backend, or `aw group research` would double-fire", and both `research_refs` and `artifact_rename` import the type from `plans_refs`.
- THE TEST FILE'S PLAN HELPERS NOW FIT, WHICH THEY DID NOT WHEN `qhcojn` WAS AUTHORED. `tests/test_group_verb_policy.py` carries `_seed_plan_record`, `_run_group_plans` and `_run_rename_plans`, all driving `cli.main` in-process (so `ccbe60`'s wrong-checkout trap does not apply). `qhcojn`'s warning not to reuse `_run_group` still holds for that OTHER helper (hardcoded selector `zzzzzz`, no `--apply`). SUPERSEDED AT REVIEW: `qhcojn` has since extended `_seed_plan_record` with `kind=` and `item_dependencies=` (F-14), so no helper edit is needed.
- THE EDITABLE INSTALL POINTS AT THE MAIN CHECKOUT (`ccbe60`): a `-m agent_workflows` subprocess from a lane imports the MAIN tree, so a test can PASS while the tree under test is unfixed. Every measurement here pinned `PYTHONPATH` and verified the resolved `agent_workflows.__file__`.
- SHARED CHECKOUT, SUITE RUNS BARE. Other agents and humans work concurrently here. Run `python3 -m pytest` with no added flags and judge the DELTA.

## Findings

Measured at HEAD `ee1f2eff2`, `PYTHONPATH` pinned to this lane, in a throwaway git repo seeded with an orchestrator (`hhh888`, `Kind: orchestrator`, Order 0), a child (`ccc333`, `Kind: child`, Order 2) and a `Kind`-less plan (`kkk555`, Order 4).

| Id | Severity | Area | What | Evidence |
|---|---|---|---|---|
| F-01 | MEDIUM | the item's own measurement reproduces | `aw group plans hhh888 --set orchset --order 5 --rename --apply` exits 0, no warning, renames `20260920-probeset-00-hhh888-orch.ipd.md` to `20260920-orchset-05-hhh888-orch.ipd.md` and writes `- Order: 5`; `aw ipd lint` on the result exits 1 with `! IPD-M104: Order: orchestrator Order must be 0`. | throwaway repo, pinned import verified to resolve into this lane |
| F-02 | MEDIUM | `aw rename plans` does it too, which the item asserts but never measures | `aw rename plans --id hhh888 --order 7 --apply` renamed `-00-` to `-07-` and wrote `- Order: 7`, exit 0. `run_mv` resolves its own order and never calls `plan_set_assign`, so it is a second write site needing the same predicate. | same probe; `run_mv` read |
| F-03 | MEDIUM | the metadata-only branch is worse | `aw group plans hhh888 --set metaset --order 6 --apply` (no `--rename`) wrote `- Set: metaset` and `- Order: 6` while the filename stayed `20260920-probeset-00-hhh888-orch.ipd.md`, so the file contradicts its own name. Same shape `e3hzyc` F-11 found for the preservation defect. | same probe |
| F-04 | HIGH | **the item's severity argument is wrong: a positional slip invalidates BOTH halves with the blessed flag value** | The item says the path is narrow because "an operator must type an explicit nonzero `--order` at an orchestrator". Measured otherwise: `aw group plans ccc333 hhh888 --set misorder --order 0 --rename --apply` exits 0 and produces a `Kind: child` at `- Order: 0` AND a `Kind: orchestrator` at `- Order: 1`. The flag is `0`, which the item itself blesses; the orchestrator is invalidated by its ARGUMENT POSITION, because `plan_set_assign` computes `start_order + i`. `--order 1` with the orchestrator first is the same shape. This is one typo from the documented Set-assembly call. | same probe, both orderings run |
| F-05 | MEDIUM | **a BARE regroup with no `--order` can write it, via the preservation fallback** | `_preserved_order` returns the filename's `NN` when no `- Order:` line exists. Measured: an orchestrator with NO `- Order:` line under a `-05-` filename, regrouped by `aw group plans rrr222 --set bareinj --rename --apply` with no `--order` at all, exited 0 and had `- Order: 5` WRITTEN INTO IT. So `e3hzyc`'s guarantee faithfully preserves an order that was never valid. Latent, not live: zero orchestrators in the tree lack an Order line. | same probe; `_preserved_order` read; corpus scan |
| F-06 | HIGH | **`qhcojn`'s prescribed predicate already returns the orchestrator verdict, so the fix is likely a DELETION** | Driving `qhcojn` OQ-02's exact shape against this lane: `orchestrator`/5 -> `'orchestrator Order must be 0'`; `orchestrator`/1 -> same; `orchestrator`/0 -> None; `child`/1 and `child`/5 -> None; `Kind`-absent at 0, 1 and 5 -> None. So if `qhcojn` landed the predicate kind-agnostically, the orchestrator half may already refuse and this plan verifies plus tests; if it narrowed to `KIND_CHILD`, the work is REMOVING the narrowing. The item's guess ("one more clause", "a second branch beside the child check") is too pessimistic in the first case and backwards in the second. | predicate shape driven directly against `ipd_schema` in this lane |
| F-07 | MEDIUM | **the repair direction works today and a careless refusal would break it** | An orchestrator seeded at `- Order: 5` under a `-05-` name was repaired by `aw rename plans --id qqq111 --order 0 --apply` to `-00-` with `- Order: 0`, exit 0. Since `--order 0` is the ONLY tooled route out of the invalid state, a predicate that judged the CURRENT order rather than the TARGET order would make every invalid orchestrator permanently unrepairable. Also measured: a bare regroup of that already-invalid orchestrator PRESERVES `- Order: 5` (exit 0), which is correct preservation behavior and not a second defect. | same probe |
| F-08 | LOW | the sweep sees it and does not refuse it, confirming the item's closing claim for this half | With the invalid orchestrator on disk `aw check plans` printed `✓ CONFORMS  3 plans checked` and exited 0; `--json` shows `check.ipd-lint-diagnostic` at `"severity": "info"` with detail `11 lint diagnostic(s) at the 'author' checkpoint: IPD-M104 Order: orchestrator Order must be 0; ...`. Visible, not gating. | `aw check plans` and `--json` on the corrupted probe |
| F-09 | MEDIUM | **NEW DEFECT, OUT OF SCOPE, FILED AS `bmhoxe` AT AUTHORING: a negative `--order` corrupts the front matter and the filename** | `aw group plans hhh888 --set negset --order -1 --rename --apply` exits 0 and produces `20260920-negset--1-hhh888-orch.ipd.md` (a DOUBLE hyphen where the two-digit `NN` facet belongs) whose front matter carries `- Order: -1` TWICE; `aw ipd lint` on the result reports `IPD-M102: Order: duplicate field` beside the `M104`. CAUSE, read not inferred: `_ORDER_LINE_RE` is `^- Order:\s*(\d+)\s*$`, whose `\d+` cannot match a leading minus, so `_set_metadata`'s substitution branch misses, its `if _SET_LINE_RE.search(text) and _ORDER_LINE_RE.search(text): return text` guard is False, and control falls through to the INSERTION branch, appending a second line. `aw rename plans --id kkk555 --order -1 --apply` corrupts identically (exit 0, two `- Order:` lines), and a later `--order 0` repair mangles the broken prefix INTO the slug (`negset-1-orch`). A `Kind: child` AND a `Kind`-less plan at `--order -1` corrupt the same way (both measured), so this plan's kind-conditional refusal catches it only INCIDENTALLY on a declared orchestrator and is NOT a fix. FILED AS BACKLOG `bmhoxe` (`bug`, `low`, `Blocks-Release: next`) with the full reproduction and cause, so the row has a real carrier rather than an obligation on the executor. | same probe, both verbs; `_ORDER_LINE_RE` and `_set_metadata` read |
| F-10 | LOW | preview advertises the invalid write | `aw group plans hhh888 --set pv --order 5 --rename` (no `--apply`) printed `--- would rename 20260920-probeset-00-hhh888-orch.ipd.md -> 20260920-pv-05-hhh888-orch.ipd.md ---` and exited 0, leaving the file untouched. Placing the check in `plan_set_assign` covers preview and apply together since it runs before the `apply` branch; assert it rather than assume it. | same probe |
| F-11 | LOW | the corpus is clean, so the refusal is preventive and nothing needs repair | Over 1136 `.ipd.md` files in `.aw/records/plans/**`: 73 carry `- Kind: orchestrator`; ZERO of those have a nonzero `- Order:`, ZERO have a nonzero filename `NN`, ZERO lack an `- Order:` line. ZERO plans carry both `- Kind: child` and `- Order: 0`. 102 plans carry no `- Kind:` line (100 `executed/`, 2 `not-executed/`). Re-measure at execution HEAD: this is a shared checkout with 195 pending plans and the denominator moves daily. | scan over `.aw/records/plans/**/*.ipd.md` |
| F-12 | LOW | `run_scaffold` re-spells the CHILD half but not the orchestrator half | Measured: `aw ipd scaffold --kind orchestrator ... --order 5` prints `error: orchestrator Order must be 0`, BYTE-IDENTICAL to the schema's message; `--kind child ... --order 0` prints `error: child Order must be >= 1`, which the schema spells `child Order must be an integer >= 1`. So the divergence hazard is proven real on one half already. Do not add a third spelling of either. | both CLI runs; both message strings compared programmatically |
| F-14 | HIGH | **`qhcojn` HAS EXECUTED AND IT IS CASE B; it also already shipped the helpers and three of the guards, and its help text will become false once this lands** (measured at review, HEAD `bf28748b8`) | `plans_refs._validate_plan_order`: `if kind != ipd_schema.KIND_CHILD: return None`, docstring "(orchestrator-at-nonzero is deferred to backlog oev4h7)"; called from `plan_set_assign` and `run_mv`. `_seed_plan_record` already takes `kind=`/`item_dependencies=`. Existing tests: `test_group_plans_orchestrator_at_order_zero_permitted`, `test_group_plans_multi_plan_order_zero_with_orchestrator_first`, `test_group_plans_bare_regroup_preserves_each_plan_order` (children only), `test_group_plans_kindless_plan_at_order_zero_permitted` (Order 0 only). Help: `--order` "(for plans, Order 0 is refused for a Kind: child; an orchestrator at 0 is permitted)"; `--allow-invalid-order` "allow assigning Order 0 to a Kind: child plan". With the narrowing removed in-process (monkeypatch, no edit) in a scratch repo: orch `--order 5` group -> rc 2 `error: plan 'hhh888' (...): orchestrator Order must be 0 (pass --allow-invalid-order to override)`; positional `ccc333 hhh888 --order 1` -> rc 2 naming `hhh888`; rename orch `--order 7` -> rc 2; with `--allow-invalid-order` -> rc 0 writing `-07-`; repair `--order 0` -> rc 0 writing `-00-`; Kind-less `--order 9` -> rc 0. |
| F-13 | LOW | the test file's plan helpers have grown since `qhcojn` was authored and now fit, with one gap | `tests/test_group_verb_policy.py` now carries `_seed_plan_record`, `_run_group_plans` and `_run_rename_plans` (added by `949enf`'s date work), all calling `cli.main` in-process. `qhcojn`'s "do not reuse the helper" warning targets the DIFFERENT `_run_group` (hardcoded `zzzzzz`, no `--apply`) and still holds for it. THE GAP: `_seed_plan_record` emits no `- Kind:` line, so it must be extended backward-compatibly for any test in this plan. | file read; helper signatures quoted |

## Proposed changes (ordered, validatable)

1. Read `qhcojn`'s landed predicate and classify it as kind-agnostic (Case A) or child-narrowed (Case B), stating which (Case B at review); run `qhcojn`'s existing guards and add only the missing refusal and guard tests in `tests/test_group_verb_policy.py` using its helpers as-is (E-01).
2. Remove the `KIND_CHILD` narrowing in `_validate_plan_order` so both verbs refuse a `Kind: orchestrator` at a nonzero RESOLVED order through `qhcojn`'s single predicate, by removing a narrowing rather than adding a branch, covering `plan_set_assign`'s two branches, `run_mv`, and preview, returning `MutationResult(2)`, and keeping `--order 0` and the `Kind`-less case permitted (E-02).
3. Re-measure the corpus at execution HEAD to confirm the refusal is preventive, reporting rather than repairing any violator (E-03).
4. Prove the bare-suite delta is empty, both sibling backends are byte-unchanged, `qhcojn`'s child refusal still fires, `e3hzyc`'s preservation still holds, and no real plan was mutated (E-04).

## Deferred / out of scope (with reason)

- THE NEGATIVE-`--order` CORRUPTION (F-09): `--order -1` writes a DUPLICATE `- Order:` line and a filename outside the `NN` grammar, because `_ORDER_LINE_RE` (`^- Order:\s*(\d+)\s*$`) cannot match a negative value so `_set_metadata` falls through from substitution to insertion. It is a REGEX AND GRAMMAR defect, not a rule-enforcement one: this plan's refusal happens to catch the orchestrator case as a side effect (a negative order is nonzero), but a `Kind`-less plan or a `Kind: child` plan at `--order -1` still corrupts (both measured), and the real fix is in `_ORDER_LINE_RE` and `_set_metadata`, which this plan does not own and whose blast radius covers the rename, group and metadata-only paths alike. FILED AT AUTHORING WITH ITS FULL MEASUREMENT AND CAUSE, not left as an obligation on the executor.
  - Carrier: bmhoxe
- `IPD-M104`'s `info` SEVERITY IN `aw check` (F-08): the diagnostic travels under the umbrella `check.ipd-lint-diagnostic` at `severity: info`, so a tree containing an invalid plan still prints `✓ CONFORMS` and exits 0. `qhcojn` already deferred this with a `Carrier-Declined` and the reasoning holds unchanged here: `k9awrq`'s executed plan records the one-umbrella-code design as deliberate, and raising the severity would change the verdict of every `aw check` run in the repository.
  - Carrier-Declined: NO DEFECT IS ASSERTED. The severity is a recorded design decision of `k9awrq`, not a gap this plan found; changing it is a new decision about that design.
- `run_scaffold`'s DUPLICATE CHILD SPELLING (F-12): `ipd_authoring.run_scaffold` spells the child half `child Order must be >= 1` against the schema's `child Order must be an integer >= 1`. The ORCHESTRATOR half, which is this plan's subject, is byte-identical in both places, so there is nothing diverged to unify here. `qhcojn` already considered and declined the child unification, and `ipd_authoring.py` is deliberately absent from `Scope-Paths`.
  - Carrier-Declined: NOTHING IS BROKEN. Both sites refuse the same states; only the child wording differs and `run_scaffold`'s refusal is already correct. Recorded as considered and left alone.
- `research_refs.run_set_assign` AND `artifact_rename.run_group_generic`: neither tree's records carry a `- Kind:` field, so `ipd_schema`'s kind-conditional Order rule has nothing to evaluate there and no analogous refusal exists to port. Both are read-only here and must be byte-unchanged (V-04). Do NOT extract a cross-backend helper: both import `MutationResult` from `plans_refs` and such a refactor would pull two more verbs' behavior inside this fence.
  - Carrier-Declined: NOT A DEFERRED DEFECT. The rule keys on `Kind`, a field only IPDs carry, so there is no equivalent gap to hand on.
- SWEEPING OR REPAIRING ANY EXISTING PLAN: measured, zero need it (F-11). If execution HEAD has gained one, E-03 REPORTS it rather than repairing it, because regrouping another party's plan in a shared checkout is what the execution contract forbids.
  - Carrier-Declined: THE SET IS EMPTY, measured rather than assumed, so a carrier would point at nothing. The refusal is preventive.
- WHETHER `--allow-invalid-order` SHOULD EXIST: decided by `qhcojn` (its E-04 and F-14, with "drop E-04 whole" named as the legitimate alternative). This plan consumes whatever that plan landed and re-opens nothing; if the flag was dropped, E-02 says to make the message read "fix the Order" and NOT to reintroduce it.
  - Carrier-Declined: ALREADY DECIDED UPSTREAM. Re-litigating a reviewed decision is not a deferred defect.

## Scope check

- Over-scope: none. One predicate widened (a deletion of its `KIND_CHILD` narrowing) serving two existing call sites, two help strings corrected, plus tests. No new flag, no new public surface, no schema edit.
- Scope-Paths justification: `agent_workflows/plans_refs.py` holds both write sites (`plan_set_assign`, where the order is resolved above the `rename` split and therefore covers the clustering AND metadata-only branches, and `run_mv`, which resolves its own) and `apply_renames`'s preview, and it is where `qhcojn`'s predicate lands. `tests/test_group_verb_policy.py` is the file that already seeds plan records and drives both verbs in-process via `cli.main`, whose helpers `qhcojn` already extended. `agent_workflows/cli.py` IS declared, for the two help strings that would otherwise describe only the child half (F-14). DELIBERATELY NOT DECLARED: `agent_workflows/command_surface.py`, because no flag name changes; `agent_workflows/ipd_schema.py`, because the rule and both message strings live there, are pinned by `tests/test_ipd_schema.py`, and are to be CONSULTED, not edited; `agent_workflows/ipd_authoring.py` (see the deferred row on its child spelling); and `agent_workflows/research_refs.py` / `agent_workflows/artifact_rename.py`, which are read-only here and would owe a `--scope-ack` if declared.
- Under-scope, stated rather than left as `none`: this plan does not fix the negative-`--order` corruption (F-09, filed), does not change `IPD-M104`'s severity in `aw check` (F-08), does not unify `run_scaffold`'s child message (F-12), does not touch either sibling backend, does not sweep or repair any existing plan (measured: zero need it), and does not add or re-decide any flag.
- A NOTE ON DEPENDENCY RATHER THAN SCOPE: this plan declares `- Item-Dependencies: executed:qhcojn` because its central deliverable is a MODIFICATION of code that plan introduces. Executing it first would mean authoring the predicate this plan then widens, which is `qhcojn`'s work done twice and reviewed once. The runner re-checks dependencies at dispatch and will mark this `dependency-blocked` rather than failing the run if `qhcojn` has not executed.

## Required tests / validation

- `python3 -m pytest` BARE before and after, both summary lines pasted, judged on the DELTA being EMPTY and never on an absolute count. Add no flags: `addopts` already supplies `-q -n auto --dist=worksteal -m 'not slow and not livecorpus'`. If a pre-existing failure appears in both runs, say so with the evidence for calling it environmental; do not fix another party's failure.
- `qhcojn`'s LANDED PREDICATE CLASSIFIED IN WRITING as Case A (kind-agnostic) or Case B (child-narrowed), with the relevant code quoted. Every later claim in this plan depends on which it is, and an executor who skips this will either add a redundant branch or "fix" something that already works.
- THE TWO REFUSAL CASES, with pre-change and post-change output pasted for each: `aw group plans <orch> --set X --order 5 --rename --apply` and `aw rename plans --id <orch> --order 7 --apply`, on a seeded `- Kind: orchestrator`. If Case A obtains and either already exits 2 before this plan's edits, SAY SO and keep the test as a regression pin; do not claim a failing-first that did not fail.
- THE FIVE MUST-NOT-BREAK CASES, each asserted separately: an orchestrator at `--order 0`; a `Kind`-less plan at a NONZERO order; the multi-plan `--order 0` Set-assembly call with the orchestrator FIRST yielding `-00-`/`-01-`/`-02-`; a bare regroup with no `--order` on a valid orchestrator preserving `- Order: 0`; and THE REPAIR DIRECTION, `aw rename plans --id <orch> --order 0 --apply` on an orchestrator already at a nonzero Order, which must SUCCEED.
- THE POSITIONAL CASE (F-04) ASSERTED EXPLICITLY: `aw group plans <child> <orch> --set X --order 0 --rename --apply` must be refused for the ORCHESTRATOR (resolved order 1) and not merely for the child, proving the check reads each plan's RESOLVED order rather than the flag.
- REFUSAL EXIT CODE AND WRITE-NOTHING PROOF: exit 2 measured UNPIPED (`cmd >/dev/null 2>&1; echo $?`), the plan file's CONTENT byte-identical afterwards (not just its name), the filename unchanged, and no `INDEX.json`/`INDEX.md` rewrite committed.
- PREVIEW REFUSES TOO: the same call without `--apply` exits 2 and prints no `--- would rename ... ---` line.
- THE MESSAGE NAMES THE PLAN, THE RULE, AND THE OVERRIDE (or "fix the Order" if `qhcojn` dropped its flag). Paste the actual message. With a multi-plan call, assert the OFFENDING plan is identified, since the operator cannot otherwise tell which of three tripped it.
- `qhcojn`'s CHILD REFUSAL STILL FIRES after the widening, run BY NODE ID with output pasted: `aw group plans <child> --set X --order 0 --rename --apply` and `aw rename plans --id <child> --order 0 --apply` both exit 2. Widening a predicate is the one change that can silently break the narrower case it grew from.
- `e3hzyc`'s PRESERVATION STILL HOLDS: a bare regroup with no `--order` writes each plan's own Order on BOTH branches. Its original regression file was deleted in commit `19313eed`, so `tests/test_group_verb_policy.py` is the only pin.
- SEEDED FIXTURES CARRY `- Item-Dependencies:` IF ANY ASSERTION TOUCHES `aw check`, or state that none does. A minimal probe plan without that line makes `aw check plans` exit 1 on `check.ipd-missing-dependency-statement`, an error unrelated to the Order rule that reads as this plan's own regression (`qhcojn` F-15 measured this and hit it during review).
- THE CORPUS RE-MEASURED at execution HEAD with the numbers pasted, and any violating plan REPORTED and left untouched.
- BOTH SIBLING BACKENDS BYTE-UNCHANGED: `git diff --stat` over `agent_workflows/research_refs.py` and `agent_workflows/artifact_rename.py`, both pasted and empty. `MutationResult`'s shape unchanged.
- NO REAL PLAN MUTATED: `git status --porcelain .aw/records/plans/` pasted, showing no rename beyond this plan's own file.
- NO FILING IS OWED: the negative-`--order` defect (F-09) was already filed at authoring as backlog `bmhoxe`. CONFIRM it still resolves and is still live rather than re-filing it, which would duplicate the item.
- `aw sanitize --agent` clean.

## Spec / documentation sync

NO SPEC FILE IS AMENDED, and the reason is that no contract changes. `ipd_schema.validate_metadata` has forbidden a `Kind: orchestrator` at a nonzero Order since before this plan, `ipd_lint` already reports it as `IPD-M104`, and `ipd_authoring.run_scaffold` already refuses it at its own write site. This plan moves WHERE that existing rule is enforced and introduces no new rule, no new flag, and no new exit code. Accordingly no `.spec.md` path appears in `Scope-Paths`, so the runners' declared-spec-edit announcement should report none for this plan; if an executor concludes a spec must change, that is a scope question to raise rather than absorb.

TWO HELP STRINGS IN `cli.py` MUST BE UPDATED, NOT OPTIONAL (resolved at review now that `qhcojn` has landed). The `--order` help reads "(for plans, Order 0 is refused for a Kind: child; an orchestrator at 0 is permitted)" and `--allow-invalid-order` reads "allow assigning Order 0 to a Kind: child plan, overriding the schema rule". After E-02 both describe only half of what the verbs refuse and override, so leaving them would ship help that misdescribes the behavior. Reword each to cover both halves (a child must be >= 1, an orchestrator must be 0) without restating the schema's message strings. `cli.py` is declared in `- Scope-Paths:` for this.

`plan_set_assign`'s AND `run_mv`'s DOCSTRINGS must state that the refusal covers BOTH Order halves. `plan_set_assign`'s already documents `e3hzyc`'s `Optional[int]` sentinel and (after `qhcojn`) the child refusal; make it say that a resolved Order violating EITHER half of `ipd_schema`'s kind-conditional rule is refused rather than written, and cross-reference the other verb so a future reader who changes one finds the other. Add this plan's id6 beside `qhcojn`'s at both sites.

## Open questions

### OQ-01: Does this plan have any code work left once `qhcojn` executes, or does it collapse to tests plus a message fix?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: RESOLVED AT AUTHORING BY MEASUREMENT, AND THE PLAN IS WRITTEN TO HOLD EITHER WAY, which is why it is non-blocking. `qhcojn` is `approved` but NOT yet executed, so its landed code cannot be read today; what CAN be measured is the predicate its OQ-02 prescribes, and that predicate ALREADY returns the orchestrator verdict with no new comparison (F-06: `orchestrator`/5 and `orchestrator`/1 yield `'orchestrator Order must be 0'`; `orchestrator`/0, `child`/1, `child`/5 and every `Kind`-absent map yield nothing). So there are exactly two outcomes, both handled explicitly in E-01 and E-02. CASE A: `qhcojn` landed it kind-agnostically, the orchestrator half already refuses, and this plan's remaining work is the seven guard and regression tests plus whatever the message needs to name the offending plan. CASE B: `qhcojn` narrowed to `KIND_CHILD`, and the work is REMOVING that narrowing, which is a deletion rather than the "one more clause" the backlog item predicts. Either way the TESTS are the irreducible deliverable, and in Case A this plan is honest about having found the code already correct rather than inventing an edit to justify itself. The item's own guidance agrees that this should be read AFTER `qhcojn` executes, which is what `- Item-Dependencies: executed:qhcojn` enforces mechanically.

### OQ-02: Should the refusal also catch a negative `--order`, given that it corrupts the file (F-09)?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: NO, AND IT MUST NOT BE MADE TO; FILED AS BACKLOG `bmhoxe` AT AUTHORING. This plan's refusal INCIDENTALLY catches a negative order on a declared ORCHESTRATOR, because `-1 != 0` and the schema returns `'orchestrator Order must be 0'` for it (measured). That is a side effect and not a fix, and leaning on it would be a false claim of coverage: the corruption is in `_ORDER_LINE_RE` (`^- Order:\s*(\d+)\s*$`, whose `\d+` cannot match a leading minus, so `_set_metadata` falls from substitution through to insertion and the file ends with TWO `- Order:` lines) and in the filename builder, which emits `negset--1-` where the two-digit `NN` facet belongs. A `Kind: child` plan AND a `Kind`-less plan at `--order -1` corrupt exactly the same way, BOTH measured, and the `Kind`-less case has NO Order rule to catch it at all, so the defect plainly belongs to the regex and the grammar rather than to the kind-conditional rule. Widening this plan to fix it would mean editing `_set_metadata` and a module-level regex shared by the rename, group and metadata-only paths, a far larger blast radius than the refusal being built. The full reproduction and cause are recorded on `bmhoxe` (`bug`, `low`, `Blocks-Release: next`), so nothing here is owed to the executor.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: `qhcojn`'s LANDED PREDICATE QUOTED and classified in writing as Case A (kind-agnostic, consulting `ipd_schema.validate_metadata` and refusing on any `Order` `MetaError`) or Case B (narrowed to `KIND_CHILD`), with the call site pasted. Then the two refusal tests and five guard tests, with pre-change output pasted for all seven: `aw group plans <orch> --set X --order 5 --rename --apply`, `aw rename plans --id <orch> --order 7 --apply`, and the guards (orchestrator at `--order 0`; `Kind`-less plan at a nonzero order; multi-plan `--order 0` with the orchestrator FIRST; bare regroup preserving `- Order: 0`; and the repair direction `--order 0` on an already-invalid orchestrator). IF A REFUSAL TEST ALREADY PASSES BEFORE ANY EDIT (the Case A outcome), say so explicitly and label it a regression pin; do NOT present it as failing-first.
  State how the tests reach the code (the file's helpers call `cli.main` in-process, which sidesteps `ccbe60`'s wrong-checkout trap; if you added a subprocess, show the pinned `PYTHONPATH`). Name the helpers reused (`_seed_plan_record`, `_run_group_plans`, `_run_rename_plans`) and confirm they were used AS-IS (they already take `kind=`, `item_dependencies=` and `allow_invalid_order=`). Paste `qhcojn`'s existing guards (`test_group_plans_orchestrator_at_order_zero_permitted`, `test_group_plans_multi_plan_order_zero_with_orchestrator_first`, `test_group_plans_bare_regroup_preserves_each_plan_order`, `test_group_plans_kindless_plan_at_order_zero_permitted`) passing by node id before and after, and show no test was added that duplicates one of them. Confirm `_run_group` was NOT reused and why.
  Every seeded fixture carries `- Item-Dependencies:` if any assertion reads `aw check`, or state that none does (`qhcojn` F-15: without it, `aw check plans` exits 1 on `check.ipd-missing-dependency-statement`, unrelated to the Order rule).
  Confirm backlog `bmhoxe` (the F-09 negative-`--order` defect) still resolves; at review it is `graduated` to pending plan `yqv6b7` (Set `negorder`, a `draft` stub), so the carrier is live; do NOT re-file it. If it has been closed or superseded in the meantime, say so and re-point the F-09 deferred row's `- Carrier:` accordingly.
  - Observed evidence: `qhcojn`'s landed predicate in `agent_workflows/plans_refs.py` was quoted and classified as Case B (narrowed to `KIND_CHILD`):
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
    The existing `qhcojn` guards were run by node id and passed:
    ```
    python3 -m pytest tests/test_group_verb_policy.py::test_group_plans_orchestrator_at_order_zero_permitted tests/test_group_verb_policy.py::test_group_plans_multi_plan_order_zero_with_orchestrator_first tests/test_group_verb_policy.py::test_group_plans_bare_regroup_preserves_each_plan_order tests/test_group_verb_policy.py::test_group_plans_kindless_plan_at_order_zero_permitted -v
    ...
    ============================== 4 passed in 5.16s ===============================
    ```
    The tests reach the code via in-process `cli.main` invocations using `_run_group_plans` and `_run_rename_plans` in `tests/test_group_verb_policy.py`, with records seeded via `_seed_plan_record` (which accepts `kind=` and `item_dependencies="none"` as-is), completely sidestepping `ccbe60` drift. `_run_group` was NOT reused because it hardcodes the selector `zzzzzz` and passes no `--apply`. Every seeded fixture carries `- Item-Dependencies: none`.
    The refusal and guard tests were run pre-change to capture the baseline failure of the refusal pins and passing of guard tests:
    ```
    =========================== short test summary info ============================
    FAILED tests/test_group_verb_policy.py::test_group_plans_metadata_only_refuses_orchestrator_at_nonzero_order
    FAILED tests/test_group_verb_policy.py::test_group_plans_multi_plan_positional_refuses_orchestrator_at_nonzero_order
    FAILED tests/test_group_verb_policy.py::test_group_plans_preview_refuses_orchestrator_at_nonzero_order
    FAILED tests/test_group_verb_policy.py::test_rename_plans_preview_refuses_orchestrator_at_nonzero_order
    FAILED tests/test_group_verb_policy.py::test_group_plans_refuses_orchestrator_at_nonzero_order
    FAILED tests/test_group_verb_policy.py::test_rename_plans_refuses_orchestrator_at_nonzero_order
    ========================= 6 failed, 3 passed in 9.96s ==========================
    ```
    Pre-change failure detail for the two primary must-fail cases:
    - `test_group_plans_refuses_orchestrator_at_nonzero_order`: `AssertionError: Expected rc 2, got 0. Output: renamed ... -> 20260920-newset-05-orc001-probe-orch.ipd.md`
    - `test_rename_plans_refuses_orchestrator_at_nonzero_order`: `AssertionError: Expected rc 2, got 0. Output: renamed ... -> 20260920-oldset-07-orc002-probe-orch-rename.ipd.md`
    Guard tests passed pre-change:
    - `test_group_plans_kindless_plan_at_nonzero_order_permitted`: PASSED
    - `test_group_plans_bare_regroup_preserves_orchestrator_order_zero`: PASSED
    - `test_rename_plans_repair_direction_orchestrator_to_order_zero_permitted`: PASSED
    Backlog carrier `bmhoxe` (F-09) confirmed active and graduated to pending plan `yqv6b7` (`.aw/records/plans/pending/20261002-negorder-01-yqv6b7-refuse-an-out-of-grammar-order-in-aw-group-and-aw-rename-and.ipd.md`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: pasted output of `aw group plans <orch> --set X --order 5 --rename --apply` AND of the metadata-only form without `--rename`, each exiting 2 with the code measured UNPIPED, plus proof NOTHING was written (file CONTENT byte-identical, filename unchanged, no INDEX rewrite). Pasted output of `aw rename plans --id <orch> --order 7 --apply` likewise exiting 2. The refusal message pasted in full, showing it names the offending plan, the rule, and the override (or "fix the Order" if `qhcojn` dropped its flag; say which, and confirm you did not reintroduce the flag).
  PROOF THE CHECK IS PER PLAN AND READS THE RESOLVED ORDER: the multi-plan call `aw group plans <child> <orch> --set X --order 0 --rename --apply` is refused naming the ORCHESTRATOR at resolved order 1, while `aw group plans <orch> <child> <child> --set X --order 0 --rename --apply` still SUCCEEDS with `-00-`/`-01-`/`-02-`. Both pasted. A refusal keyed on the flag value cannot tell these apart.
  PROOF THE PREDICATE IS THE SCHEMA'S AND THERE IS ONLY ONE: the call site quoted showing `ipd_schema.validate_metadata` invoked with a field map carrying the plan's own `Kind` and the RESOLVED Order, FILTERED on `e.field == "Order"` and not tested for truthiness (an unfiltered list carries 6-7 unrelated `required field missing` errors and would refuse every plan). Confirm by grep that NO new `order != 0`, `order == 0` or `order < 1` comparison was hand-written in `plans_refs.py`, and that the orchestrator message string appears nowhere in that file.
  PROOF THE PERMITTED CASES SURVIVE: the `Kind`-less plan at a nonzero order still succeeds; `--order 0` on an orchestrator still succeeds; and THE REPAIR DIRECTION still succeeds on an orchestrator already at a nonzero Order, which is the only tooled route out of the invalid state. All pasted.
  THE OVERRIDE: `--allow-invalid-order` on the orchestrator case exits 0, prints the `note: plan '<id6>' (...): overridden rule: orchestrator Order must be 0` line, and writes. THE HELP: `aw group plans --help` and `aw rename plans --help` excerpts pasted, showing both the `--order` and `--allow-invalid-order` help now describe both halves. PREVIEW REFUSES: the same call without `--apply` exits 2 and prints no `would rename` line. Confirmation the refusal returns `MutationResult(2)` like the verb's existing refusals and reaches `apply_renames` never. `run_mv`'s diff shown to add only the refusal, leaving its Order-preservation tiers and date handling untouched.
  - Observed evidence: Post-change CLI probe measurements:
    1. `aw group plans hhh888 --set newset --order 5 --rename --apply`:
       ```
       exit: 2
       error: plan 'hhh888' (20260920-oldset-00-hhh888-orch.ipd.md): orchestrator Order must be 0 (pass --allow-invalid-order to override)
       ```
       Nothing written: file content byte-identical, filename unchanged, no INDEX rewrite.
    2. Metadata-only `aw group plans hhh888 --set newset --order 5 --apply`:
       ```
       exit: 2
       error: plan 'hhh888' (20260920-oldset-00-hhh888-orch.ipd.md): orchestrator Order must be 0 (pass --allow-invalid-order to override)
       ```
    3. Dry-run preview `aw group plans hhh888 --set newset --order 5 --rename`:
       ```
       exit: 2
       error: plan 'hhh888' (20260920-oldset-00-hhh888-orch.ipd.md): orchestrator Order must be 0 (pass --allow-invalid-order to override)
       ```
       No `would rename` line emitted.
    4. `aw rename plans --id hhh888 --order 7 --apply`:
       ```
       exit: 2
       error: plan 'hhh888' (20260920-oldset-00-hhh888-orch.ipd.md): orchestrator Order must be 0 (pass --allow-invalid-order to override)
       ```
    5. Dry-run preview `aw rename plans --id hhh888 --order 7`:
       ```
       exit: 2
       error: plan 'hhh888' (20260920-oldset-00-hhh888-orch.ipd.md): orchestrator Order must be 0 (pass --allow-invalid-order to override)
       ```
    6. Override arm `aw group plans hhh888 --set newset --order 5 --rename --apply --allow-invalid-order`:
       ```
       exit: 0
       note: plan 'hhh888' (20260920-oldset-00-hhh888-orch.ipd.md): overridden rule: orchestrator Order must be 0
       renamed .aw/records/plans/pending/20260920-oldset-00-hhh888-orch.ipd.md -> .aw/records/plans/pending/20260920-newset-05-hhh888-orch.ipd.md
       wrote        .aw/records/plans/INDEX.json, INDEX.md (1 plans)
       ```
    7. Multi-plan positional check:
       `aw group plans ccc333 hhh888 --set posset --order 1 --rename --apply` (child at resolved order 1, orch at resolved order 2):
       ```
       exit: 2
       error: plan 'hhh888' (20260920-oldset-00-hhh888-orch.ipd.md): orchestrator Order must be 0 (pass --allow-invalid-order to override)
       ```
       `aw group plans hhh888 ccc333 ddd444 --set asmset --order 0 --rename --apply` (orch at 0, child1 at 1, child2 at 2):
       ```
       exit: 0
       renamed ... -> ...-00-hhh888-orch.ipd.md
       renamed ... -> ...-01-ccc333-child1.ipd.md
       renamed ... -> ...-02-ddd444-child2.ipd.md
       wrote        .aw/records/plans/INDEX.json, INDEX.md (3 plans)
       ```
    8. Permitted cases survive:
       - Orchestrator at `--order 0`:
         `exit: 0, renamed ... -> 20260920-permset-00-hhh888-orch.ipd.md`
       - Kind-less plan at nonzero order (`--order 5`):
         `exit: 0, renamed ... -> 20260920-permset-05-kkk555-nokind.ipd.md`
       - Repair direction on invalid orchestrator at order 5 via `aw rename plans --id qqq111 --order 0 --apply`:
         `exit: 0, renamed ...-05-qqq111-bad.ipd.md -> ...-00-qqq111-bad.ipd.md`
    9. Single schema predicate in `agent_workflows/plans_refs.py`:
       ```python
       def _validate_plan_order(text: str, order: int) -> Optional[str]:
           from agent_workflows import ipd_schema
           from agent_workflows.runner_shared import _read_kind

           kind = _read_kind(text)
           if not kind:
               return None
           fields = {"Kind": kind, "Set": "set", "Order": str(order)}
           for err in ipd_schema.validate_metadata(fields):
               if err.field == "Order":
                   return err.message
           return None
       ```
       Grep check confirms no new `order != 0`, `order == 0` or `order < 1` comparison was hand-written in `plans_refs.py`, and the orchestrator error message string appears nowhere in `plans_refs.py` code.
    10. Help strings updated in `agent_workflows/cli.py`:
        - `--order`: "(for plans, a child Order must be >= 1, an orchestrator Order must be 0)."
        - `--allow-invalid-order`: "rename/group: allow assigning an invalid Order to a plan (child Order 0 or orchestrator Order nonzero), overriding the schema rule; result will fail aw ipd lint with IPD-M104."
    11. `run_mv` adds only the refusal call, returning `MutationResult(2)` before `apply_renames`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: the corpus scan RE-RUN at execution HEAD with numbers pasted: total `.ipd.md` files under `.aw/records/plans/**`, how many carry `- Kind: orchestrator`, how many of those have a nonzero `- Order:`, a nonzero filename `NN`, or no `- Order:` line, and how many plans carry both `- Kind: child` and `- Order: 0`. Authored baseline for comparison: 1136 total / 73 orchestrators / 0 nonzero Order / 0 nonzero filename NN / 0 missing an Order line / 0 child-at-Order-0. Re-measured at review: 1313 total / 85 orchestrators / 0 violating (nonzero or missing Order, or nonzero filename NN). State explicitly whether any plan on disk would now be refused by the new check. IF ONE EXISTS, show that it was REPORTED and NOT repaired, with the reason (shared checkout; another party's plan).
  - Observed evidence: Corpus scan re-measured at execution HEAD `c525370883d2f2ab0571cf7409cae6a4143adbf4` using `artifact_naming.parse_uniform_permissive` and `runner_shared._read_kind`:
    - Total `.ipd.md` files: 1329
    - Kind: orchestrator count: 86
    - Orchestrators with nonzero `- Order:`: 0
    - Orchestrators with nonzero filename `NN`: 0
    - Orchestrators missing `- Order:`: 0
    - Kind: child with `- Order: 0`: 0
    - Violators found: 0
    Zero plans on disk are in a violating state or would be refused by the new check. The refusal is purely preventive.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: the BARE `python3 -m pytest` summary line from BEFORE and from AFTER, both pasted verbatim, the delta stated and shown EMPTY, and the flags used stated as none. `git diff --stat` over `agent_workflows/research_refs.py` and `agent_workflows/artifact_rename.py`, both pasted and empty, with confirmation `MutationResult`'s shape is unchanged. `qhcojn`'s CHILD refusal re-run BY NODE ID and pasted, proving the widening did not break the narrower case it grew from (`aw group plans <child> --set X --order 0` and `aw rename plans --id <child> --order 0` both exit 2). Pasted evidence that a bare regroup with no `--order` still preserves each plan's own Order on BOTH branches (`e3hzyc`'s guarantee; its own regression file was deleted in `19313eed`). `git status --porcelain .aw/records/plans/` pasted, showing no rename beyond this plan's own file and no committed INDEX churn. Confirmation that the F-09 carrier `bmhoxe` still resolves (it was filed at authoring, so no new filing is owed). `aw sanitize --agent` output, clean.
  - Observed evidence:
    1. Bare `python3 -m pytest` run before and after (no added flags; `addopts` used as configured):
       - Before:
         `6663 passed, 2 skipped, 3 warnings in 487.61s (0:08:07)`
         `NOTE: 259 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all`
       - After:
         `6674 passed, 2 skipped, 3 warnings in 640.15s (0:10:40)`
         `NOTE: 259 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all`
       - Delta: exactly +11 passed tests (the 11 new tests added to `tests/test_group_verb_policy.py`), 0 failures, 0 regressions. Failure delta is completely empty.
    2. Sibling backends check:
       `git diff --stat agent_workflows/research_refs.py agent_workflows/artifact_rename.py` output is empty. `MutationResult` shape unchanged.
    3. `qhcojn`'s child refusal re-run by node id:
       ```
       python3 -m pytest tests/test_group_verb_policy.py::test_group_plans_refuses_child_at_order_zero tests/test_group_verb_policy.py::test_rename_plans_refuses_child_at_order_zero -v
       ============================== 2 passed in 14.67s ==============================
       ```
    4. Preservation on both branches re-run by node id:
       ```
       python3 -m pytest tests/test_group_verb_policy.py::test_group_plans_bare_regroup_preserves_each_plan_order tests/test_group_verb_policy.py::test_group_plans_bare_regroup_preserves_orchestrator_order_zero -v
       ============================== 2 passed in 15.61s ==============================
       ```
    5. Clean plan directory: `git status --porcelain .aw/records/plans/` output is empty (no real plans mutated, no INDEX churn).
    6. F-09 carrier `bmhoxe` active and graduated to `yqv6b7` (`.aw/records/plans/pending/20261002-negorder-01-yqv6b7-refuse-an-out-of-grammar-order-in-aw-group-and-aw-rename-and.ipd.md`).
    7. Sanitizer clean:
       `aw sanitize --agent`
       `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["leak-scan"],"next":null}`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Explicit human approval is required before execution; an agent may record it only with `aw ipd set approved <path> --by-human --message ...`. All open questions (OQ-01, OQ-02) are resolved. LIFECYCLE: under `aw oc run`/`aw agy run` the runner owns begin/finalize and the move to `executed/`; executing by hand, finish with `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` carries pasted evidence; never a hand-rolled `git mv`.

DEPENDENCY: this plan declares `- Item-Dependencies: executed:qhcojn`, which is MET at review (`qhcojn` is in `executed/`). `qhcojn` introduces the predicate this plan widens, and executing them in the other order means authoring that predicate twice. The runner sorts by dependency depth and re-checks edges at dispatch, so an unmet edge marks this item `dependency-blocked` and continues rather than failing the run; no human step is needed to enforce the order.

EXECUTION CONTRACT. Commit only the paths this plan declares, through `aw commit <plan> -- <paths>`; never `git add -A`, never `-a`, never push, never `--no-verify`, and never create a tag or release. This is a shared checkout: do not revert, stage, or clean another party's uncommitted work, verify the staged set with `git diff --cached --name-only` before every commit, re-verify after any failed raw commit (a rejected hook can restore a co-worker's path into the index), and unstage anything that is not yours with `git restore --staged <path>`, never with a bare `git reset` or `git stash`. Do not mutate any real plan under `.aw/records/plans/` as a test; use fixtures and `tmp_path` repos. Do not commit regenerated `INDEX.json`/`INDEX.md`. PASTE THE ACTUAL RUNNER OUTPUT for every `V-*`; a claimed count is not a count.

THE SCOPE FENCE IS A DECLARATION, NOT A STOP SIGN. If the work genuinely requires a path outside the two declared, MAKE the edit and JUSTIFY it to `aw ipd finalize` with a `--scope-reason` (and acknowledge any declared-but-unmodified path with a `--scope-ack`); do not halt over a scope question. One such path is anticipated: `agent_workflows/ipd_schema.py`, which must NOT need an edit (the rule is to be consulted) and whose modification would be a real scope change to raise. DO stop and report for a genuinely unsafe condition: another party concurrently editing `plans_refs.py` in a way you cannot safely combine, or a symbol this plan cites (`plan_set_assign`, `run_mv`, `_preserved_order`, `_set_metadata`, `validate_metadata`, `runner_shared._read_kind`) being absent at execution HEAD.

IT IS A LEGITIMATE OUTCOME FOR E-02 TO FIND THE CODE ALREADY CORRECT. If `qhcojn` landed its predicate kind-agnostically (OQ-01's Case A), the orchestrator half may already refuse, and the honest report is "already enforced, here is the proof, here are the regression pins that were missing", NOT a manufactured edit. Do not invent a change to make the plan look productive, and do not skip the guard tests on the grounds that the behavior is already right: the five must-not-break cases and the two refusal pins are the deliverable in that case.

READ F-04, F-06 AND F-07 BEFORE WRITING ANY CODE. F-04: the real accidental path is POSITIONAL (`start_order + i`), so a multi-plan `--order 0` with the orchestrator named second invalidates both plans while the flag value looks blessed; a check on the flag sees nothing. F-06: the prescribed predicate already returns the orchestrator verdict, so the likely edit is a DELETION and not the "one more clause" the backlog item predicts. F-07: `--order 0` on an orchestrator is the ONLY tooled repair route, so a predicate judging the CURRENT order instead of the TARGET order would make every invalid orchestrator permanently unrepairable.

---
id: guti33
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/guti33.jsonl; use `aw show guti33`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Grade the plain moved scope-target finding as advisory and publish the severity contract the rule is registered against

## Concern

`check.scope-path-target-stale` is registered `error` for all three of its classifications (`check_engine.RULE_REGISTRY`, the entry whose comment reads "Registered `error` because a stale target makes the plan unexecutable as written"). That justification is TRUE of `moved-terminal` and `vanished` and FALSE of plain `moved`: `runner_shared.execute_item`'s own refusal (the block commented "planstale 6h8j1r E-04 ... item-local dispatch refusal on moved-terminal or vanished") filters to exactly those two and lets `moved` through to the launcher, and spec `25kzda` Section 5.7 states in prose that "A plain `moved` target ... remains fully editable; refusing it would cause false refusals on runnable plans". So the repository already RULES that `moved` does not stop the work, and then grades it at the tier that stops a gate. The exposure is measured, not hypothetical: dozens of literal `.aw/records/` Scope-Paths entries exist across pending plans (76 at review, 78 at authoring, concentrated in `specs/approved/`, `plans/executed/` and the volatile `backlog/open/`; F-09 states why the figure is a range), nothing rewrites a citing plan's `Scope-Paths` when the target changes status (`status_set.apply_status_change` relocates the file with `git_mv` and never calls `artifact_refs.plan_reference_rewrites`, which is the rewriter `aw rename` uses), and findings are CONTINUOUSLY live: four at authoring and two at review, every one a plain `moved` and every one caused by a correct `open -> graduated` backlog transition the runner itself performed, with the authoring three fixed by their own plans' reviews and two fresh ones arriving in the same day (F-01). The backlog item asserts "0 pending entries are stale at the time of filing"; that is no longer true, and the recurrence rather than any snapshot count is the case.

## Scope

IN: (a) re-tier the PLAIN `moved` classification to `info` (NOT `warning`, and that difference is the plan's single most load-bearing measurement, see F-05) while `moved-terminal` and `vanished` stay `error`, by stamping a per-finding severity in `check_scope_path_target_stale` the way `check_durable_carrier` already stamps its own staged tier, leaving the registry entry at `error` so an unclassified finding still fails toward visible; (b) amend the registry comment and spec `25kzda` Section 5.7's paragraph so the published contract states the severity split rather than only the refusal split; (c) extend `tests/test_scope_path_target_stale.py` with behavior tests pinning the per-classification severity and the resulting exit code; (d) one CHANGELOG line. OUT: changing WHICH classifications the rule reports (all three still report, which is the design `6h8j1r` F-8 states and which this plan must not quietly narrow); changing the runner's refusal set; the backlog item's option (c), teaching every status setter to rewrite citing `Scope-Paths` (see OQ-01, which routes the underlying cause to the maintainer with its cost measured, and the Deferred section, which carries it); repairing whatever live stale entries exist in other agents' pending plans (not this plan's files, see the shared-checkout rule, and the population turns over daily per F-01); and `agent_workflows/doctor.py`, which never runs this rule at all (F-07).

## Goal

Make `check.scope-path-target-stale` grade each of its three classifications at the tier that matches what the repository already decided the classification MEANS: `moved-terminal` and `vanished` stop the work and stay `error`, while a plain `moved` does not stop the work and becomes `info`, the one tier `artifact_core.drift_exit_code` genuinely exempts. The rule keeps reporting all three, so nothing becomes invisible; what changes is that a routine, correct status transition on a cited artifact stops setting an exit code on a plan whose only defect is a stale path string.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: Re-measure the base, because every number this plan acts on is about a LIVE tree

- [x] E-01 RE-MEASURE THE FIVE BASE FACTS at the executing HEAD and paste each, because this plan's entire justification is a set of measurements over a tree other agents are changing concurrently, and review measured EVERY ONE of them moving in a single day (F-01, F-04). (1) THE SEVERITY MAPPING: drive `artifact_core.drift_exit_code` with a one-element list for each of `error`, `warning`, `info`, `""`, and with `[]`, and paste the five results. (2) THE LIVE FINDING POPULATION: run `check_engine.check_scope_path_target_stale(Path("."))` and print, per finding, its location and the classification substring in its detail, plus the count per classification. Report it as an OBSERVATION, never as a bar: a count of zero is a legitimate tree state and does NOT invalidate this plan, because the re-tier is correct for the classification regardless of how many instances happen to exist this hour. (3) THE REACHABILITY: print whether `check_engine.check_type(Path("."), "plans")` yields any finding whose rule is `check.scope-path-target-stale` (expected False, because the rule rides the `types == ["all"]` seam), and the exit codes of `python3 -m agent_workflows check plans` and `python3 -m agent_workflows check all`. (4) THE REGISTRY TIER: print `check_engine.rule_spec("check.scope-path-target-stale")`. (5) THE TEST BASELINE AS A NODE-ID SET: run bare `python3 -m pytest` BEFORE touching anything and paste the summary line plus every `FAILED`/`ERROR` node id. The base is NOT green (two pre-existing failures measured at review); this set, not a count, is what E-06 compares against. STOP AND REPORT, changing nothing, if (1) shows `warning -> 0`, because the entire severity argument in F-05 then rests on a predicate that has changed and the right response is to re-review this plan rather than implement a conclusion drawn from a different `drift_exit_code`.
  - Depends on: none
  - Expected outcome: five exit codes pasted with `info` and `[]` alone yielding 0; the live finding list with a per-classification count, stated as an observation; the reachability answer with both command exit codes; the registered `RuleSpec` printed; and the pre-existing failing node-id set pasted. These are the figures E-02, E-03, E-05 and E-06 write from, so no later item restates a number this item did not produce.
  - Execution state: performed

### Task group 2: Stamp the per-classification severity where the classification is already known

- [x] E-02 In `agent_workflows/check_engine.py`, inside `check_scope_path_target_stale`, stamp an EXPLICIT per-finding severity onto the `Drift` it constructs: `info` when `stale.classification` is `SCOPE_STALE_MOVED`, and `error` for `SCOPE_STALE_MOVED_TERMINAL` and `SCOPE_STALE_VANISHED`. Pass it as the `severity=` keyword on the `_core.Drift(...)` construction, which `enrich_drift` then PRESERVES rather than overwriting (`enrich_drift` reads `severity=drift.severity or spec.severity`, so an explicitly stamped value wins and an unstamped one falls back to the registry). THERE IS EXACTLY ONE `Drift` CONSTRUCTION AND ONE `enrich_drift` CALL IN THIS FUNCTION, measured at review by walking the function's AST (F-13): the `if stale.resolved: / else:` branching above it computes only the `detail`, `observed` and `recovery` STRINGS, then falls through to a single shared `drift.append(enrich_drift(_core.Drift(str(path), _SCOPE_PATH_TARGET_STALE_RULE, detail), ...))`. So this item adds ONE keyword argument at ONE site. Derive the tier from a single module-level mapping (classification -> severity) placed beside the three `SCOPE_STALE_*` constants rather than an inline conditional, because the mapping is the self-documenting form and because a future refactor that does split the emit into two branches then cannot let them disagree. DO NOT change the registry entry's tier: it stays `error`, for the same reason `check.ipd-uncarried-obligation` stays `error` while `evaluate_durable_carrier` downgrades per plan via `carrier_severity_for_plan`, namely that anything the downgrade does not reach must fail toward visible. DO NOT change which classifications are reported, and DO NOT change `stale_record_scope_paths`, which is the shared predicate the runner also calls: this item must not be able to alter the runner's refusal set.
  - Depends on: E-01
  - Expected outcome: `git diff agent_workflows/check_engine.py` shows the new classification-to-severity mapping and a `severity=` argument on the ONE `Drift` construction in `check_scope_path_target_stale`, with no edit to `stale_record_scope_paths`, no edit to the `RULE_REGISTRY` tier, and no change to which classifications are emitted. If the executor finds MORE than one `Drift` construction in the function at the executing HEAD, another agent has refactored it: stamp every one of them from the same mapping and say so in V-02 rather than treating the count as a defect.
  - Execution state: performed

- [x] E-03 In the SAME file, amend the `RULE_REGISTRY` comment for `check.scope-path-target-stale` so the published justification stops being false for one of its three classifications. It currently reads "Registered `error` because a stale target makes the plan unexecutable as written" and then insists "THE RULE REPORTS ALL THREE CLASSIFICATIONS, including plain `moved` ... Do not harmonize the check down to the runner's subset." Both halves must survive, because the second is a real design decision `6h8j1r` F-8 made and this plan does not reverse it. Add: that the REGISTERED tier is the fail-closed default and the EVALUATOR stamps `info` for plain `moved`; that the severity split therefore MATCHES the runner's action split while the REPORTING split deliberately does not; that `info` and not `warning` is the advisory tier because `artifact_core.drift_exit_code` exempts only `info` (cite the measurement from E-01, and the `check.stale-index-missing` precedent directly above in the same registry, whose comment already records this exact dilemma); and that a plain `moved` finding is still REPORTED and still worth fixing, it just does not set an exit code. Comment-only in this item: change no behavior here.
  - Depends on: E-02
  - Expected outcome: the registry comment states the severity split, names `drift_exit_code`'s exemption as the reason the advisory tier is `info`, cites the `check.stale-index-missing` precedent, and retains the existing prohibition on narrowing the reported set. No behavior change in this item's diff.
  - Execution state: performed

### Task group 3: Pin the new contract by execution, not by comment

- [x] E-04 Extend `tests/test_scope_path_target_stale.py` with behavior tests for the severity contract this plan creates. Cover: (1) a plain `moved` finding, enriched through `check_engine.enrich_drift`, carries severity `info` and a one-element list containing it yields `artifact_core.drift_exit_code(...) == 0`; (2) a `moved-terminal` finding carries `error` and yields exit code 1; (3) a `vanished` finding carries `error` and yields exit code 1; (4) a MIXED tree containing both a plain `moved` and a `moved-terminal` entry still yields exit code 1, which is the property that proves the downgrade did not make the rule toothless; (5) all three classifications are still REPORTED (the finding count is unchanged by this plan), asserted by classification substring in the detail, so a future change that silences `moved` instead of downgrading it fails a test. Build each case with the existing module's own fixture style (a `tempfile.TemporaryDirectory` repo with the artifact written at its real location and the plan declaring the stale one), call the real functions, and assert on real return values. Do NOT read `check_engine.py` source with `inspect`, `ast`, regex, or substring search; do NOT assert a registry census, a caller count, or the presence of any comment text; and do NOT assert the LIVE tree's finding count, which moves with other agents' work (F-01 measured it moving from 0 to 4 in four days).
  - Depends on: E-02
  - Expected outcome: new tests in `tests/test_scope_path_target_stale.py` that FAIL at the base (the `moved` case asserts `info` where the base stamps `error`) and PASS after E-02, and that would fail again if a future change silenced the `moved` classification or promoted it back to a gating tier.
  - Execution state: performed

### Task group 4: Keep the specification and the code saying the same thing

- [x] E-05 AMEND SPEC `25kzda` Section 5.7 so the specified contract carries the severity split. The paragraph following the refusal-class table already states the ACTION split correctly ("the runner refuses only `moved-terminal` and `vanished` ... `aw check` reports all three classifications so a maintainer can correct the declared path"). Add to that same paragraph that `aw check` grades a plain `moved` at `info`, the advisory tier that does not set an exit code, while `moved-terminal` and `vanished` are graded `error`; and state WHY in one clause: a plain `moved` names a stale string on a plan that remains executable, so it must be visible without failing a gate. Keep the existing sentences intact rather than rewriting them: they are the reason the runner's narrower refusal is legitimate, and they are cited by `runner_shared`'s refusal block. THIS EDIT IS WHY `.aw/records/specs/approved/20260826-25kzda-01-25kzda-aw-run-deterministic-run-and-verify.spec.md` IS DECLARED IN `- Scope-Paths:`, which is what makes the amendment visible to both runners' pre-run spec-edit announcement and to the finalize scope gate (AGENTS.md, "A PLAN MAY AMEND A SPEC, AND MUST DECLARE IT"). Do NOT change the spec's `- Status:`, do NOT touch its refusal-class table row (the `scope_target_stale` reason string is consumed by code), and write no em or en dash.
  - Depends on: E-02, E-03
  - Expected outcome: `git diff` on the spec shows only the Section 5.7 paragraph gaining the severity split, with the existing action-split sentences unchanged, the refusal-class table untouched, and the spec's status and metadata unchanged.
  - Execution state: performed

- [x] E-06 Verify the whole change and record it. (1) Run the suite BARE as `python3 -m pytest` and paste the actual summary line, then compare the FAILING NODE-ID SET against the set E-01 re-derived at the base; treat as blocking only a node id absent from that base set. Do NOT compare counts and do NOT treat the plan's authoring figures as the bar: the base is NOT green (two pre-existing failures measured at review, one date-dependent and one non-reproducing; see the Required tests section). (2) Run `python3 -m agent_workflows check all`, paste its exit code, and state the per-severity breakdown of the `check.scope-path-target-stale` findings specifically (obtained by enriching them), NEVER a total finding count compared against a number written here. (3) Confirm `python3 -m agent_workflows check plans` exit code is UNCHANGED from E-01's measurement, which proves this plan did not alter the fail-closed CI step's behavior in either direction. (4) Run `aw sanitize --agent; echo rc=$?`. (5) Confirm the spec diff contains no em or en dash with a LOCALE-INDEPENDENT probe, not with `grep -P '[\x{2013}\x{2014}]'`: run `git diff -- .aw/records/specs/ | python3 -c "import sys; [print(i, repr(l)) for i, l in enumerate(sys.stdin, 1) if '\u2013' in l or '\u2014' in l]"` and show it printing nothing. THE REASON IS MEASURED (F-14): GNU grep 3.11 accepts `\x{...}` only in a UTF-8 locale and under `LC_ALL=C` it FAILS with "character code point value in \x{} is too large" and exit 2, writing nothing to stdout, so a pipeline or CI shell with a C locale makes the check pass VACUOUSLY on prose that does contain a dash. Python decodes the literal regardless of locale. (6) Add ONE `CHANGELOG.md` line in the existing entry style, with no em or en dash, naming the re-tiering and the reason.
  - Depends on: E-02, E-03, E-04, E-05
  - Expected outcome: suite summary pasted and reconciled against the re-derived base measured in E-01 (NOT against any count written in this plan); `aw check all` exit code reported with this rule's per-severity breakdown; `aw check plans` exit code shown unchanged; sanitizer rc 0; the locale-independent dash probe printing nothing on the spec diff; one CHANGELOG line added.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Cite code by SYMBOL or by a quoted content string; a bare line offset expires before execution (spec `ipd-structure-and-linting` Section 10.2; advisory `IPD-C801`). Every citation in this plan names a symbol or quotes a string for that reason.
- SEVERITY HAS TWO CONTRACTS in this repository and conflating them is the mistake this plan exists to correct in one rule. The EXIT-CODE contract is `artifact_core.drift_exit_code`, whose body is "return 1 if any(getattr(d, "severity", "") != "info" for d in drift) else 0", so `info` is the ONLY non-failing tier. The LIFECYCLE-GATE contract is `work_cmd._validate_plan_via_engine`, which treats `warning` as a printed non-blocking advisory and whose docstring states the distinction under the heading "NOTE ON STAGED SEVERITY AND THE TWO-CONTRACTS DISTINCTION (IPD s7cu7n)". Pending plan `wm40yl` (Set `warnadvisory`, from backlog `1dvtiq`) is publishing this contract in `docs/cli-output-contract.md`; this plan does not duplicate that work and does not depend on it.
- SEVERITY IS STAMPED PER FINDING WHEN A RULE NEEDS A TIER ITS REGISTRY ENTRY CANNOT EXPRESS, and the established shape is `_core.Drift(..., severity=<tier>)`, preserved by `check_engine.enrich_drift` because it reads `severity=drift.severity or spec.severity`. In-tree users: `check_durable_carrier` (per-plan tier from `carrier_severity_for_plan`), the `check.collisions-not-checked` notice, and the `check.spec-criteria-uncovered` emitter. This plan follows that shape rather than adding a second registry entry or a second rule id.
- AN UNREGISTERED RULE ID FALLS BACK TO `_DEFAULT_RULESPEC`, measured severity `error`, so the failure direction for anything unclassified is deliberately strict. That is why E-02 leaves the registry entry at `error` and downgrades only in the evaluator.
- `aw check <type>` and `aw check all` DO NOT RUN THE SAME RULES. `check_types` runs the cross-tree full-sweep seam only in the `types == ["all"]` branch, and `check.scope-path-target-stale` rides that seam beside `check.from-spec-dangling` and `check.graduated-to-*`. A per-type run emits an `info`-severity `check.collisions-not-checked` notice naming the limit.
- A plan that changes behavior a spec describes SHOULD carry the spec amendment in the same change and MUST declare the `.spec.md` file in `- Scope-Paths:` (AGENTS.md). E-05 does both.
- Tests must exercise behavior and assert on real outputs; a test that reads production source text or counts symbols is forbidden (AGENTS.md "TEST OUTCOMES, NOT CODE STRUCTURE"; GUIDING_PRINCIPLES P16).
- Run the suite BARE as `python3 -m pytest`; do not add `-n0`, a second `-q`, or `-p no:randomly` (AGENTS.md "HOW TO RUN THE SUITE").
- This is a SHARED CHECKOUT. Whatever live findings E-01 re-derives will sit in OTHER AGENTS' pending plans; repairing them is not this plan's work and editing them would sweep another party's files into this plan's commit. Do not expect the plans authoring named: the population turned over completely in one day (F-01).
- A DASH CHECK MUST NOT BE WRITTEN AS `grep -P '[\x{2013}\x{2014}]'`. Added at review (F-14): that idiom is locale-dependent and under `LC_ALL=C` it exits 2 with a diagnostic on stderr and nothing on stdout, so "no output" reads as a pass over prose that does contain a dash. Use a decode-in-source probe (`python3 -c` matching `'\u2013'`/`'\u2014'`) and report its exit status.
- EVERY LIVE COUNT IN THIS PLAN IS CONTEXT, NOT A BAR, AND REVIEW MEASURED WHY. Between authoring and review, one day apart, the live stale-finding population went 4 -> 2 in entirely different plans, `check plans` went 54 -> 63 findings, `aw check all` 58 -> 68, the `.aw/records/` Scope-Paths census 78 -> 76 with its per-tree split reshuffled, and the bare suite went from `3312 passed` to `2 failed, 3445 passed`. Each figure is retained in the Findings table as the measurement that motivated a judgement; none may be used as an acceptance criterion, per the live-artifact re-derivation convention.
- Commit through `aw commit guti33 -- <paths>`; never `git add -A`, never `-a`, never push.

## Findings

| # | Location (at authoring) | Finding |
| --- | --- | --- |
| F-01 | live tree, `check_engine.check_scope_path_target_stale(Path("."))` | THE ITEM'S CENTRAL PREMISE HAS FLIPPED, AND IN THE DIRECTION THAT STRENGTHENS THE CASE. Backlog `9xap30` says "NOT URGENT: 0 pending entries are stale at the time of filing, so nothing fires today". Measured at authoring: FOUR findings, every one a plain `moved`, in three pending plans: `aisk5z` (two entries), `2misq5` (one) and `dta75n` (one), each declaring a `.aw/records/backlog/open/...backlog.md` path for an item now in `graduated/`. Each move was CORRECT and was performed BY THE RUNNER: the graduated items' own history lines read "2026-09-29 set (aw backlog): graduated by run run-20260928T235632Z-1358353: aisk5z" and "graduated by run run-20260929T021205Z-3914774: 2misq5". **RE-MEASURED AT REVIEW, ONE DAY LATER: the population is now TWO, both still plain `moved`, and in DIFFERENT plans (`mc6r92` of Set `hv8zlg`, `qkwu1r` of Set `p7dtbr`); all three authoring plans had their declarations corrected at their own reviews, and two new plans acquired the same defect in the interval.** That churn is the finding's real substance and it is stronger than either snapshot: the population is NOT a growing backlog of neglect, it is a STEADY STATE that regenerates as fast as reviewers clear it, so the count is worthless as a bar while the recurrence is the argument. NO LATER ITEM MAY COMPARE AGAINST 4, AGAINST 2, OR AGAINST ANY COUNT WRITTEN HERE: E-01 re-derives the population and the only property this plan asserts is that plain `moved` findings exist and are generated by correct tooling behavior. |
| F-02 | `status_set.apply_status_change`; `artifact_refs.plan_reference_rewrites` | THE CAUSE IS SINGLE-SOURCED AND NAMEABLE, WHICH IS WHY OPTION (c) IS A REAL ALTERNATIVE AND NOT A STRAW MAN. `apply_status_change` is the ONE record-type-agnostic setter behind `aw backlog set`, `aw specs set`, `aw ipd set` and bare `aw set`; it computes a destination with `record_placement.resolve_transition_path` and relocates with `_core.git_mv` (its comment: "RELOCATE WITH `git mv`, NOT write-then-unlink"). It rewrites many FIELDS on the moved record and rewrites NO CITATION anywhere else. The rewriter that would be needed already exists and is used by a different verb: `artifact_refs.plan_reference_rewrites` / `apply_reference_rewrites`, driven by an old-name-to-new-name map, fence-masking and permalink-masking aware, which `aw rename` calls. So option (c) is "call the existing rewriter from the existing setter", not new machinery. What makes it materially larger than the item suggests is the BLAST RADIUS: that rewriter edits every citing file across `REFERENCE_SCAN_ROOTS`, so a routine `aw backlog set graduated` would begin modifying other plans, which interacts with the begin/finalize frozen-`Scope-Paths` contract (`ipd_lifecycle.receipt_is_current`: a changed `Scope-Paths` entry "still invalidates the receipt"). A setter that silently edits an IN-FLIGHT plan's frozen region would stale its begin receipt mid-execution. That is a genuine design question, so OQ-01 routes it to the maintainer instead of this plan choosing it. |
| F-03 | `check_engine.check_types`, the `if types == ["all"]:` branch; `check_engine.check_type(Path("."), "plans")` driven; `.github/workflows/tests.yml` | THE RULE IS NOT REACHABLE FROM THE CI STEP THE ITEM FEARS, AND THE ITEM'S CONDITIONAL IS THEREFORE MORE CONDITIONAL THAN IT READS. The item worries "if this rule family is ever treated fail-closed in CI the way the release-gate family now is". Measured, and CONFIRMED at review: `check_scope_path_target_stale` is called at exactly ONE site (`check_engine.py`, inside the `if types == ["all"]:` full-sweep branch of `check_types`), so `check_type(repo, "plans")` yields rules `check.ipd-carrier-finished-unverified`, `check.ipd-lint-diagnostic`, `check.ipd-uncarried-obligation`, `check.lifecycle-transition-invalid`, `check.plan-spec-link-missing`, `check.scope-drift` and NOT this one. The fail-closed CI steps in `.github/workflows/tests.yml` are `check plans`, `check releases`, `check backlog` and `check release-gates`; `check_release_gates` yields no finding of this rule either (driven: zero). There is no `aw check all` step in CI. So today the finding reds `aw check all` for a human and nothing in CI. This is an ARGUMENT FOR ACTING ANYWAY, not against: `aw check all` is the command the tree's own `check.collisions-not-checked` notice tells every agent to run ("run `aw check all` to validate cross-tree id6/setid uniqueness"), and it is red right now for stale path strings alone. A SECOND REACHABILITY SURFACE, ADDED AT REVIEW: `work_cmd._validate_plan_via_engine` (which gates `aw commit` and `aw work begin`) ALSO cannot see this rule, because it filters `_ce.check_type(repo_root, "plans")` to the one plan being committed and that call omits the full-sweep seam. So the re-tier changes no lifecycle-gate behavior either, in either direction, and the plan does not need to reason about the second (`warning`-is-advisory) severity contract at all. |
| F-04 | `python3 -m agent_workflows check plans` -> exit 1; `python3 -m agent_workflows check all` -> exit 1 | BOTH SURFACES ARE ALREADY RED AT BASE, SO NEITHER EXIT CODE CAN SERVE AS THIS PLAN'S VALIDATION SIGNAL, AND NEITHER CAN THEIR FINDING COUNTS. At authoring: `check plans` 54 findings, `check all` 58. RE-MEASURED AT REVIEW ONE DAY LATER: `check_type(repo, "plans")` returns 63 findings (33 `check.plan-spec-link-missing` at `info`, 12 `check.ipd-uncarried-obligation` at `error`, 6 `check.ipd-carrier-finished-unverified` at `info`, 6 `check.ipd-lint-diagnostic` at `info`, 5 `check.lifecycle-transition-invalid` at `error`, 1 `check.scope-drift` at `error`) and `aw check all --agent` reports `"findings":68`. Every single number moved in one day. THE ONLY STABLE FACTS, and the only ones any item may rely on, are: both surfaces exit 1 at base for reasons unrelated to this rule, and the non-`info` population is non-empty. CONSEQUENCE FOR V-ITEMS: "aw check all exits 0" is UNACHIEVABLE and must not be written as a validation bar; neither may a total finding count be compared against any figure in this plan. The achievable bar is a per-severity breakdown of THIS RULE's findings, which is what E-06 and V-06 demand. This is the same trap review `cnzrxb` PR-001 caught ("E-01's `warn`/`warning` TIER STILL EXITS 1, so 'aw check plans exits 0' was unachievable as written") and that review `nllamb` PR-702 caught again on this very rule ("F-10 records '32 findings and exits 0 ... every finding is `info`-class'; the gate is RED"). |
| F-05 | `artifact_core.drift_exit_code` driven; the `check.stale-index-missing` registry comment | THE REVIEWER'S RECOMMENDED SHAPE (b) DOES NOT ACHIEVE ITS OWN GOAL, AND THIS IS THE SINGLE MOST IMPORTANT CORRECTION AUTHORING MAKES. Review `6h8j1r` PR-308 recommends "`warning` for `moved`" so severity tracks "does this stop the work". Measured directly: `error -> 1`, `warning -> 1`, `info -> 0`, `"" -> 1`, `[] -> 0`. So `warning` FAILS THE GATE IDENTICALLY TO `error` and shape (b) would change a label while leaving the exit code exactly as it is, achieving nothing the item asked for. The correct advisory tier is `info`. The precedent is not inferred, it is WRITTEN DOWN in the same registry a few entries above, for the identical dilemma: `check.stale-index-missing`'s comment reads "MISSING -> `info`, the ONLY non-failing severity. `artifact_core.drift_exit_code` fails the gate for anything that is not `info`, so `warning` here would still exit 1 on every fresh clone and every fresh worktree". `check.ipd-uncarried-obligation`'s comment records the same measurement independently ("a `warning` grandfather tier would exit 1 with 106 findings on a clean tree and fail the CI"). Three authors have now reached for `warning` meaning advisory and been corrected; this plan must not be the fourth. |
| F-06 | `check_engine.enrich_drift`; `check_durable_carrier`; `check_types`' `check.collisions-not-checked` emitter | THE MECHANISM FOR A PER-CLASSIFICATION TIER ALREADY EXISTS AND IS PROVEN, so this plan needs no new machinery and no second rule id. `enrich_drift` reads `severity=drift.severity or spec.severity`, so a `Drift` constructed with an explicit `severity=` keeps it and an unstamped one inherits the registry tier. Driven to confirm: a `Drift(..., severity="info")` on this rule id enriches to `info` and `drift_exit_code` returns 0; the same `Drift` with no severity enriches to `error` and returns 1. Existing users of the same shape: `check_durable_carrier` stamps `carrier_severity_for_plan`'s per-plan tier, and the `check.collisions-not-checked` notice stamps `severity="info"` inline. The ALTERNATIVE of splitting the rule into two registered ids (`...-stale-blocking` and `...-stale-advisory`) is REJECTED: a rule id is a published contract consumed by `aw check --agent`, `finding_dict`, and `doctor`, and two ids would mean two entries in every consumer and a rename of a shipped id for no behavioral gain. |
| F-07 | `doctor.probe_artifacts`, which calls `check_engine.check_type` per type plus `check_collisions` and `check_status_untooled`; `python3 -m agent_workflows doctor --agent` driven | `aw doctor` NEVER SEES THIS RULE, so it is correctly OUT of this plan's scope and `doctor.py` must not be declared. `probe_artifacts` runs `check_type` per type (which excludes the full-sweep seam, F-03) and then appends only `check_collisions` and `check_status_untooled`; review confirmed the three call sites by reading `doctor.py`. Driven at authoring: `doctor --agent` reported 119 findings and ZERO of rule `check.scope-path-target-stale`. THE 119 IS CONTEXT, NOT A BAR (it moves with the tree, like every other count in this plan); the load-bearing half is the ZERO, which follows structurally from the one call site F-03 names and is therefore stable. A reviewer might reasonably expect a severity change to need a `doctor` counterpart; measured, there is nothing there to change. |
| F-08 | `runner_shared.execute_item`, the block commented "planstale 6h8j1r E-04 (backlog mlc6mj): item-local dispatch refusal on moved-terminal or vanished" | THE RUNNER'S REFUSAL MUST NOT MOVE, AND THE IMPLEMENTATION SHAPE IS WHAT GUARANTEES THAT. The dispatch gate calls the SHARED predicate `stale_record_scope_paths` and then filters to `SCOPE_STALE_MOVED_TERMINAL` and `SCOPE_STALE_VANISHED` itself, recording `scope_target_refused` and disposition `fail-gate`. It reads no severity at all. So E-02's edit to `check_scope_path_target_stale` (the CHECK function) cannot alter dispatch behavior by construction, PROVIDED the shared predicate is untouched, which is why E-02 states that prohibition explicitly. The existing test `test_14_dispatch_moved_negative_reaches_launcher_and_check_reports` already pins the negative half (a plain `moved` reaches the launcher) and must keep passing unchanged. |
| F-09 | pending plans' `- Scope-Paths:`, parsed with `ipd_schema.parse_scope_paths` | THE EXPOSED POPULATION IS ROUGHLY 75 TO 80 ENTRIES, WIDER THAN THE ITEM'S SPEC-ONLY FRAMING, which matters because it is the reason this is worth fixing once rather than case by case. Authoring counted 78 literal `.aw/records/` Scope-Paths entries across pending plans; review re-derived 76 one day later, and the per-tree split moved too (`specs/approved/` 14 -> 17, `plans/executed/` 11 -> 9, `backlog/open/` 9 -> 5, `backlog/graduated/` 0 -> 3), which is the SAME churn F-01 and F-04 record and is why the figure is stated as a RANGE here rather than as a number any item could compare against. THE STABLE PROPERTIES, which is all this finding claims: the population is large (dozens, not a handful), it spans many record trees rather than specs alone, and the most volatile portion is `backlog/open/`, because graduating an item is a routine act every production run performs. The item counted "7 pending plans cite a spec by its status directory"; the spec half is real (any `specs/approved/` entry becomes a finding the day that spec advances) but the BACKLOG half is what actually fired first (F-01). No E-item or V-item depends on this figure. |
| F-10 | `ipd_schema._scope_path_entry_error`; `ipd_lifecycle._scope_match`, both driven | A STATUS-AGNOSTIC GLOB IS A LEGAL SCOPE ENTRY, WHICH MATTERS AS THE AUTHOR-SIDE MITIGATION A REVIEWER WILL ASK ABOUT. Driven: `.aw/records/backlog/**/<name>.backlog.md` passes `_scope_path_entry_error` (returns None), survives `parse_scope_paths` intact, and `_scope_match` matches it against the same file under `open/`, `graduated/` and `done/` while correctly REJECTING a different file in the same directory. `stale_record_scope_paths` skips any entry containing `*`, `?` or `[`, so such an entry can never produce this finding. So an author who wants immunity from status churn already has a supported spelling today, with no code change. This plan does NOT mandate it (that would be a convention change for every plan author, well beyond a severity re-tier) and does not document it as guidance either; it is recorded here so a reviewer can see the option exists and judge whether a separate guidance item is wanted. |
| F-11 | `stale_record_scope_paths` driven on a scratch repo with a not-yet-created records path | THE `vanished` TIER HAS A FALSE-POSITIVE SHAPE THIS PLAN DELIBERATELY DOES NOT TOUCH, and naming it protects the plan's fence. A plan that will CREATE a records artifact (for instance a backlog item it is about to file) and declares that path gets classified `vanished`. REPRODUCED INDEPENDENTLY AT REVIEW on a scratch repo: a plan text declaring `.aw/records/backlog/open/20260930-new-01-newid6-thing.backlog.md` against a tree where that file does not exist returns `StaleScopePath(path=..., classification='vanished', resolved=())`, and `vanished` is in the runner's refusal set, so such a plan is `fail-gate`d before its session starts. The shape is therefore MEASURED and not merely noticed; the mitigation is also measured and already available (F-10's status-agnostic glob is skipped by the predicate entirely, and so is any non-`.aw/records/` path). Whether the classification should fire at all is a genuine question about `vanished`, not about `moved`, and it is out of this plan's scope: the item asks only about the `moved` tier, and widening to `vanished` would change a REFUSAL rather than a report. |
| F-12 | `ipd_lifecycle.receipt_is_current`; `frozen_region_comparison`; `runner_shared.compute_scope_reconciliation` | THIS PLAN'S OWN EXECUTION IS SAFE FROM THE MECHANISM IT IS FIXING, which is worth stating because the class of defect is exactly "a record moved under a plan". This plan declares four paths and NONE of them is a `.aw/records/` path that can change status: one source file, one test file, one spec (whose status is not being changed, E-05 forbids it) and `CHANGELOG.md`. The spec IS under `.aw/records/`, so if another agent advanced `25kzda` out of `approved/` mid-execution, this plan's own entry would become a plain `moved` finding, at `info` after E-02, and the begin receipt would NOT be affected (the receipt freezes the entry STRING, and the string does not change when the file moves). Its finalize would then report the declared path as in-scope-unmodified if the file were gone, which `compute_scope_reconciliation` auto-acknowledges. So the failure mode is a visible advisory, not a stranded lane. |
| F-13 | `check_scope_path_target_stale`, walked with `ast` at review | ADDED AT REVIEW (PR-901). E-02 AND V-02 BOTH SAID "BOTH `Drift` CONSTRUCTIONS" AND THERE IS ONLY ONE. Walking the function's AST returns `Drift` constructions: 1, `enrich_drift` calls: 1, at a single `drift.append(...)`; the `if stale.resolved: / else:` branching above it computes only the `detail`, `observed` and `recovery` STRINGS and then falls through to that one shared emit. The consequence was not cosmetic: V-02 demanded evidence of a `severity=` argument on two sites, so an executor who did the work CORRECTLY could not satisfy its own validation item and would either hunt for a second site that does not exist or split the emit into two branches to make the evidence producible, which is a gratuitous refactor of a shared function driven by a wrong claim. Both items now say ONE, instruct the executor to stamp every construction found from the same mapping if a concurrent refactor has added one, and the single-mapping instruction is re-justified on self-documentation and future-proofing rather than on a nonexistent drift risk. |
| F-14 | GNU grep 3.11 driven on a fixture containing U+2013 and U+2014, with and without `LC_ALL=C` | ADDED AT REVIEW (PR-904). THE DASH CHECK PRESCRIBED IN E-06, V-05 AND THE REQUIRED TESTS SECTION CAN PASS VACUOUSLY. `grep -nP '[\x{2013}\x{2014}]'` matches correctly in a UTF-8 locale (driven: both dash lines reported, exit 0), but under `LC_ALL=C` it FAILS with `grep: character code point value in \x{} or \o{} is too large` and exit 2, printing NOTHING to stdout. An executor who only observes "no output" therefore records a PASS over prose that does contain a dash, and the failure is invisible because the diagnostic goes to stderr. The repository's own code treats the locale as variable (`run_evidence.DEFAULT_ENV_ALLOWLIST` carries both `LANG` and `LC_ALL`, i.e. the runner captures them as environment that can differ), so a UTF-8 locale is not a safe assumption. The probe is replaced by a locale-independent `python3 -c` form that decodes `\u2013`/`\u2014` in source rather than in the regex engine, and V-05 now also requires the probe's exit status so a vacuous pass is distinguishable from a real one. NOTE this same `grep -P` idiom appears in many other pending plans; correcting them is not this plan's work and is not proposed here. |

## Proposed changes (ordered, validatable)

1. Re-measure the severity mapping, the live finding population, the rule's reachability from each `aw check` surface, the registered tier, AND the pre-existing failing test node-id set at the executing HEAD (E-01), so no later step acts on a number this plan wrote at authoring. Review measured every one of those figures moving within a day, including the suite going from green to two pre-existing failures, so this item is the plan's load-bearing first step rather than a formality.
2. Stamp an explicit per-classification severity in `check_scope_path_target_stale`: `info` for plain `moved`, `error` for `moved-terminal` and `vanished`, via one module-level mapping, leaving both the shared predicate and the registry tier untouched (E-02).
3. Amend the registry comment so the published justification covers all three classifications and names `drift_exit_code`'s `info`-only exemption as the reason the advisory tier is `info` (E-03).
4. Pin the contract with behavior tests covering each classification's severity, the resulting exit codes, the mixed-tree case, and the unchanged reported set (E-04).
5. Amend spec `25kzda` Section 5.7 so the specified contract carries the severity split beside the action split it already carries (E-05).
6. Verify (bare suite compared as a failing-node-id SET against E-01's re-derived base, `aw check all` with this rule's per-severity breakdown, `aw check plans` unchanged, sanitizer, and a LOCALE-INDEPENDENT no-dash probe on the spec diff) and add one CHANGELOG line (E-06).

## Deferred / out of scope (with reason)

- TEACHING THE STATUS SETTERS TO REWRITE CITING `Scope-Paths`, the backlog item's option (c), which removes the CAUSE instead of grading the symptom. DEFERRED TO THE MAINTAINER rather than dropped, because F-02 measured a real design hazard in it: the rewriter that would be called (`artifact_refs.apply_reference_rewrites`) edits every citing file across the reference scan roots, and a setter that silently edits an IN-FLIGHT plan's frozen `Scope-Paths` would stale that plan's begin receipt mid-execution (`ipd_lifecycle.receipt_is_current`: a changed entry "still invalidates the receipt"). That is a decision about risk appetite and about the setter's contract, which AGENTS.md reserves to the human. OQ-01 carries the question with the cost measured.
  - Carrier: es7wdp
- THE `vanished` CLASSIFICATION'S FALSE-POSITIVE SHAPE measured in F-11: a plan that declares a records artifact it is about to CREATE is classified `vanished` and is therefore in the set the runner HARD-REFUSES before a session starts. Out of scope because the item asks about the `moved` tier only and this concerns a REFUSAL rather than a report, so fixing it would change what the runner will run, which is a materially larger change than a severity re-tier. THIS PLAN'S EXECUTOR IS OWED NOTHING HERE and must NOT file an item for it: the `Carrier-Declined` below records the measurement that settles the question, and the earlier wording ("needs its own item, which this plan's executor must file") contradicted that decline and was removed at review.
  - Carrier-Declined: NOTHING IS OWED YET, AND REVIEW RE-EXAMINED THIS RATHER THAN ACCEPTING IT. The authoring rationale claimed the shape was "noticed" rather than "measured"; review REPRODUCED the classification independently on a scratch repo (F-11), so that half of the rationale is withdrawn: the shape IS measured. The declining stands on the OTHER half, which review also measured: driving `stale_record_scope_paths` over every pending plan returns ZERO entries classified `moved-terminal` or `vanished`, so no live plan is refusable on this shape, and whether declaring a to-be-created records path is legitimate authoring practice (rather than an authoring error the predicate correctly catches) is genuinely undecided. An item filed now would assert that the predicate is WRONG, which no measurement here establishes; the predicate refusing a path that does not exist is defensible behavior. A reviewer who judges otherwise should file the item against `vanished` with that argument, not inherit it from this plan, whose fence is the `moved` tier.
- PUBLISHING THE SEVERITY TIER CONTRACT IN `docs/`, which is the ROOT CAUSE of the repeated `warning`-means-advisory error F-05 documents. Already owned by pending plan `wm40yl` (Set `warnadvisory`, from backlog `1dvtiq`), whose `- Scope-Paths:` is `docs/cli-output-contract.md, tests/test_severity_tier_contract.py, CHANGELOG.md, agent_workflows/check_engine.py`. This plan must not duplicate that documentation or touch `docs/`.
  - Carrier: 1dvtiq
- REPAIRING WHATEVER LIVE STALE ENTRIES EXIST AT EXECUTION, the population F-01 measured. They sit in OTHER agents' pending plans and correcting them would edit files this plan does not own, which the shared-checkout rule forbids. NO PLAN IS NAMED HERE ON PURPOSE: the three plans authoring named (`aisk5z`, `2misq5`, `dta75n`) had all been corrected by their own reviews within a day, and two different plans (`mc6r92`, `qkwu1r`) had acquired the same defect, so naming the population would date instantly. They are also not a defect this plan needs to remove: after E-02 each becomes a visible `info` advisory that the owning plan's own author or reviewer can fix.
  - Carrier-Declined: NO DEFECT IS OWED BY ANYONE, AND THE CHURN MEASURED AT REVIEW IS THE REASON. Each stale entry is one string in a plan that is still pre-execution and will be read by a reviewer before it executes, and the evidence that this works is direct: all three entries authoring found were fixed at their owning plans' reviews within one day (every one recorded as a review finding in `.aw/records/reviews/`, for example `aisk5z`'s PR-001 and `dta75n`'s PR-D02). Filing an item to change another agent's in-flight plan text would create work whose only correct executor is that plan's own reviewer, and the population it named would be stale before the item was read.
- ADDING AN `aw check all` STEP TO CI, which F-03 measured as absent. Out of scope and deliberately not proposed: `check all` is red at base for reasons entirely unrelated to this rule (F-04: exit 1 with a non-`info` population from `check.ipd-uncarried-obligation`, `check.lifecycle-transition-invalid`, `check.scope-drift` and others), so adding the step would red `main` immediately. It is also a CI policy decision rather than a rule-severity one.
  - Carrier-Declined: NOT A DEFECT AND NOT THIS PLAN'S TO PROPOSE. The absence of the step is a deliberate consequence of `aw check all` being red, which is itself the aggregate of several tracked items; a carrier here would duplicate them and would assert that the step SHOULD exist, which is a maintainer's call about CI policy. Recorded so a reviewer does not read the silence as a claim that CI covers this rule.

## Scope check

- Over-scope: none. The behavior change is confined to the tier stamped on findings produced by one check function. The shared predicate, the runner's refusal set, the registry tier, the reported classification set, and every other rule are untouched.
- Under-scope: DELIBERATE AND NAMED IN TWO PLACES. This plan grades a SYMPTOM and leaves the CAUSE (a setter that moves a record without rewriting citations) to the maintainer via OQ-01, on F-02's measurement that the fix has a real hazard rather than because it is inconvenient. It also leaves the `vanished` false-positive shape (F-11) alone, because that governs a refusal rather than a report. A reviewer who believes the cause must be fixed in the same change should say so, and the correct response is to retire this plan to `superseded/` in favor of a plan carrying the maintainer's answer to OQ-01, not to widen this one into every status setter.
- `.aw/records/specs/approved/20260826-25kzda-01-25kzda-aw-run-deterministic-run-and-verify.spec.md` is declared because E-05 amends that spec's Section 5.7 in the same change as the behavior it describes, per AGENTS.md. No other spec is touched and no spec status changes.

## Required tests / validation

- BASELINE: RE-DERIVE IT, AND DO NOT ASSUME IT IS GREEN. At authoring, bare `python3 -m pytest` reported `3312 passed, 2 skipped, 3 warnings in 103.61s` with `207 tests were deselected by -m/-k`, and this section asserted "the suite is GREEN at base, so ANY failure after this change is this plan's and is blocking". **THAT ASSERTION WAS FALSIFIED AT REVIEW, ONE DAY LATER: bare `python3 -m pytest` reports `2 failed, 3445 passed, 2 skipped, 3 warnings in 71.50s`.** The two failures are PRE-EXISTING, UNRELATED to this plan's four declared paths, and of DIFFERENT KINDS, which is why both are named here rather than summarized:
  - `tests/test_backlog.py::BacklogPreservationTests::test_release_exempt_setter_roundtrip_and_parity` is a DATE-DEPENDENT failure, reproducible in isolation: it asserts a history line dated `2026-09-30` and the setter writes `2026-10-01`. It will keep failing until someone fixes the test, so an executor must expect it.
  - `tests/test_ipd_lifecycle_cli.py::RollbackFailureSemanticsTests::test_two_process_lock_wait_succeeds` did NOT reproduce when re-run in isolation (it passed), so it is a flake or an order/parallelism interaction, not a deterministic failure.
  So the correct bar is a SET COMPARISON, not a count and not "green": re-derive the failing node-id SET at the executing base BEFORE making any edit, paste it, and treat as blocking only a node id that is NOT in that set. A bare count comparison would have an executor of this plan conclude their own one-keyword change broke two unrelated modules. Record the pre-existing failures' node ids in V-06 so the comparison is auditable.
- `tests/test_scope_path_target_stale.py`, extended (E-04): plain `moved` enriches to `info` and yields `drift_exit_code == 0`; `moved-terminal` and `vanished` each enrich to `error` and yield 1; a mixed tree yields 1; all three classifications still appear in the reported findings. Behavior only, real functions, real return values, no source introspection, no live-tree counts.
- Every pre-existing test in that module must keep passing UNCHANGED (16 at authoring and still 16 at review, but count them at the executing HEAD rather than asserting the figure), and two of them are load-bearing here: `test_09_check_scope_path_target_stale` (the `moved-terminal` check-function case, which must still report and must still be `error`) and `test_14_dispatch_moved_negative_reaches_launcher_and_check_reports` (which pins that a plain `moved` reaches the launcher, i.e. the runner's refusal set did not move). A failure in either is a real regression and must stop execution.
- `python3 -m agent_workflows check all`: report the exit code and the PER-SEVERITY BREAKDOWN of the `check.scope-path-target-stale` findings only, obtained by enriching them. NEVER assert "exits 0": F-04 measured a large non-`info` population at base from unrelated rules (58 findings at authoring, 68 at review), so a clean exit is unachievable and asserting it would make this plan unexecutable. Equally, never compare the TOTAL against either figure.
- `python3 -m agent_workflows check plans`: exit code UNCHANGED from the E-01 measurement (expected 1, driven by unrelated `error`-tier rules). This is the proof that the fail-closed CI step's behavior is untouched in both directions.
- NO EN OR EM DASH IN THE AMENDED SPEC PROSE, checked with a LOCALE-INDEPENDENT probe and its exit status reported: `git diff -- .aw/records/specs/ | python3 -c "import sys; [print(i, repr(l)) for i, l in enumerate(sys.stdin, 1) if '\u2013' in l or '\u2014' in l]"` prints nothing and exits 0. Do NOT use `grep -nP '[\x{2013}\x{2014}]'` for this: F-14 measured it exiting 2 with EMPTY stdout under `LC_ALL=C`, so "no output" would be a vacuous pass.
- `aw sanitize --agent; echo rc=$?` reporting rc 0.

## Spec / documentation sync

- SPEC `25kzda` (`.aw/records/specs/approved/20260826-25kzda-01-25kzda-aw-run-deterministic-run-and-verify.spec.md`) IS AMENDED BY THIS PLAN, in Section 5.7, and the file is declared in `- Scope-Paths:` so the amendment is announced by both runners before the run and reconciled by the finalize scope gate (AGENTS.md). WHY THE AMENDMENT IS REQUIRED RATHER THAN OPTIONAL: Section 5.7 currently specifies the ACTION split ("the runner refuses only `moved-terminal` and `vanished` ... `aw check` reports all three classifications so a maintainer can correct the declared path") and says nothing about severity, so after E-02 the shipped code would grade findings in a way the specification does not describe. Leaving it unamended is exactly the spec-code drift the house rule exists to prevent, and this rule's severity is the contract another plan would be reviewed against. The spec's `- Status:` is NOT changed and its refusal-class table row is NOT touched (its `scope_target_stale` reason string is consumed by code).
- NO `docs/` EDIT. The severity tier contract's publication in `docs/cli-output-contract.md` is owned by pending plan `wm40yl`; duplicating it here would create two statements of one contract (GUIDING_PRINCIPLES P8).
- One `CHANGELOG.md` line (E-06), in the existing entry style, no em or en dashes.

## Open questions

### OQ-01: Should a record status transition REWRITE citing `Scope-Paths` entries, removing the cause this plan only grades?

- Blocking: no
- Status: open
- Owner: maintainer
- THE QUESTION. Backlog `9xap30`'s option (c) is to teach the status setters to rewrite citing `Scope-Paths` the way `aw rename` already rewrites references, which removes the cause rather than grading the symptom. This plan implements (b'), the advisory re-tier, and asks whether (c) should follow.
- WHAT AUTHORING MEASURED, so the maintainer is not deciding blind (F-02). The setter is single-sourced: `status_set.apply_status_change` is the ONE handler behind `aw backlog set`, `aw specs set`, `aw ipd set` and bare `aw set`, and it already relocates with `_core.git_mv`. The rewriter exists and is proven: `artifact_refs.plan_reference_rewrites` plus `apply_reference_rewrites`, driven by a name map, fence- and permalink-masking aware, used today by `aw rename`. So the change is "call the existing rewriter from the existing setter", which is SMALLER than the item's "touches every status setter" suggests.
- THE HAZARD, which is the actual reason this is not simply done here. That rewriter edits every citing file across `REFERENCE_SCAN_ROOTS`, which includes other plans. A plan mid-execution has a begin receipt freezing its `Scope-Paths`, and `ipd_lifecycle.receipt_is_current` treats a changed entry as invalidating ("a different `Scope-Paths` entry ... still invalidates the receipt"). So a routine `aw backlog set graduated` could stale an unrelated in-flight plan's receipt and strand its lane at finalize, which is precisely the class of loss measured in run `run-20260917T023628Z-4108757` (three stranded items, $95.71, 3h10m) that `rcptwiden` `63425h` exists to prevent. A safe (c) therefore needs a rule for in-flight plans (skip them and report, or rewrite and re-freeze), and that is a contract decision, not an implementation detail.
- IF ANSWERED YES, the work is a NEW plan (it touches `status_set.py` and the reference machinery, neither declared here), and this plan's re-tier remains correct regardless: even with rewriting, a hand-authored or externally-moved record still produces a plain `moved`, and it should still be advisory.
- IF UNANSWERED, execute this plan as authored. The re-tier is independently correct and does not presuppose either answer, and whatever live findings exist are advisory rather than absent either way, so an unanswered question costs nothing and must not hold the plan.
- Carrier: es7wdp

### OQ-02: Should the advisory tier for plain `moved` be `info` rather than the reviewer's recommended `warning`?

- Blocking: no
- Status: resolved
- Owner: this plan's author
- Resolution or deferral rationale: YES, `info`, AND THIS IS A MEASUREMENT RATHER THAN A PREFERENCE, which is why it is resolved here rather than sent to the maintainer. Review `6h8j1r` PR-308 recommends `warning`; `artifact_core.drift_exit_code` is "return 1 if any(getattr(d, "severity", "") != "info" for d in drift) else 0" and was driven to confirm `error -> 1`, `warning -> 1`, `info -> 0`, `"" -> 1`, `[] -> 0`. So `warning` fails a gate exactly as `error` does and shape (b) would relabel without changing any behavior the item complains about, which is not a risk-appetite call but a factual dead end. The repository has already written this down twice for the same dilemma: `check.stale-index-missing`'s registry comment ("`info`, the ONLY non-failing severity ... `warning` here would still exit 1 on every fresh clone") and `check.ipd-uncarried-obligation`'s ("a `warning` grandfather tier would exit 1 with 106 findings on a clean tree and fail the CI"). Backlog `1dvtiq` records three independent authors making this same error and being corrected at review. The maintainer's risk-appetite question is genuinely "should a plain `moved` gate anything at all", and answering NO (the item's own framing, the reviewer's recommendation, and the runner's existing behavior all agree) determines the tier mechanically.

### OQ-03: Should the registry entry itself be re-tiered to `info`, instead of stamping per finding?

- Blocking: no
- Status: resolved
- Owner: this plan's author
- Resolution or deferral rationale: NO, resolved from repository evidence. Re-tiering the REGISTRY would make ALL THREE classifications non-failing, including `moved-terminal` and `vanished`, which genuinely make a plan unexecutable and which the runner hard-refuses. The registry tier is also the fallback for anything the evaluator does not reach, and `_DEFAULT_RULESPEC` was driven to confirm the repository's chosen direction for unclassified findings is `error`, so leaving the registry strict and downgrading in the evaluator keeps the failure direction correct. The in-tree precedent is explicit: `check.ipd-uncarried-obligation` is registered `error` while its evaluator downgrades per plan, and its comment states the reason verbatim ("registering the ADVISORY tier here instead would make an unclassified finding non-failing, whereas registering `error` means anything the downgrade does not reach fails toward visible"). The rejected alternative of two separate rule ids is addressed in F-06: a rule id is a published contract and splitting one buys no behavior.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: PASTE all five measurement blocks verbatim: (1) the five `drift_exit_code` results with their input severities, showing `info` and `[]` alone yielding 0 and `warning` yielding 1; (2) the live `check_scope_path_target_stale` findings with each location and classification, plus the per-classification count, labelled an observation (a count of 0 is acceptable and must not be read as a failure); (3) the boolean for whether `check_type(repo, "plans")` contains this rule, and the exit codes of `check plans` and `check all`; (4) the printed `rule_spec("check.scope-path-target-stale")` tuple; (5) the pre-change bare-suite summary line and the full set of `FAILED`/`ERROR` node ids. A `warning -> 0` in (1) means STOP; state explicitly that it did not occur.
  - Observed evidence: PASS. Detailed evidence recorded below.
    (1) Severity mapping exit codes:
    ['error'] -> 1
    ['warning'] -> 1
    ['info'] -> 0
    [''] -> 1
    [] -> 0
    Confirmed: warning -> 0 did NOT occur; only info and [] yield 0.

    (2) Live finding population (observation):
    Total findings: 4
    Location: .aw/records/plans/pending/20260929-sklbrt-01-h8e3sm-mint-an-id6-for-the-two-live-legacy-specs-so-they-are-reacha.ipd.md
    Detail: Scope-Paths entry '.aw/records/backlog/open/20260929-tf4jz5-01-tf4jz5-repair-qrokie-fabricated-filename-date.backlog.md' is moved (resolved: .aw/records/backlog/graduated/20260929-tf4jz5-01-tf4jz5-repair-qrokie-fabricated-filename-date.backlog.md)
    Location: .aw/records/plans/pending/20260929-sklbrt-01-h8e3sm-mint-an-id6-for-the-two-live-legacy-specs-so-they-are-reacha.ipd.md
    Detail: Scope-Paths entry '.aw/records/plans/pending/20260929-j84jg3-01-949enf-resolve-a-plan-filename-date-from-the-name-before-inventing.ipd.md' is moved-terminal (resolved: .aw/records/plans/executed/20260929-j84jg3-01-949enf-resolve-a-plan-filename-date-from-the-name-before-inventing.ipd.md)
    Location: .aw/records/plans/pending/20260930-p7dtbr-01-qkwu1r-teach-the-integration-poll-rung-that-a-mid-merge-base-is-not.ipd.md
    Detail: Scope-Paths entry '.aw/records/backlog/open/20260928-p7dtbr-01-p7dtbr-poll-rung-cannot-see-merge-in-progress.backlog.md' is moved (resolved: .aw/records/backlog/graduated/20260928-p7dtbr-01-p7dtbr-poll-rung-cannot-see-merge-in-progress.backlog.md)
    Location: .aw/records/plans/pending/20260930-zdsf35-01-mg8bag-migrate-the-35-cold-status-research-docs-from-the-hot-root-i.ipd.md
    Detail: Scope-Paths entry '.aw/records/plans/pending/20260929-zftbta-01-68hdic-report-a-dangling-record-citation-in-packaged-source-as-a-ch.ipd.md' is moved-terminal (resolved: .aw/records/plans/executed/20260929-zftbta-01-68hdic-report-a-dangling-record-citation-in-packaged-source-as-a-ch.ipd.md)
    Counts per classification: {'moved': 2, 'moved-terminal': 2}

    (3) Reachability:
    check_type(Path("."), "plans") has check.scope-path-target-stale: False
    python3 -m agent_workflows check plans rc=1
    python3 -m agent_workflows check all rc=1

    (4) Registry tier:
    rule_spec: RuleSpec(severity='error', assurance='repository', determinism='deterministic', invariant='')

    (5) Pre-change bare-suite baseline:
    3559 passed, 2 skipped, 3 warnings in 130.54s (0:02:10)
    FAILED/ERROR node ids: set() (0 failing node ids at base)
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: PASTE `git diff agent_workflows/check_engine.py`. It must show the classification-to-severity mapping and a `severity=` argument on EVERY `Drift` construction in `check_scope_path_target_stale` (review measured exactly one; state the count you found). Then PASTE proof of the three negatives this item promised, each as a command and its real output: `git diff` contains no change inside `stale_record_scope_paths` (show the diff is confined to the check function and the new mapping constant); the `RULE_REGISTRY` entry for this rule still reads `"error"`; and the emitted finding COUNT on a fixture containing one entry of each classification is still 3 (nothing was silenced). Also PASTE, from a scratch fixture, the enriched severity of one finding of each classification.
  - Observed evidence: PASS. Detailed evidence recorded below.
    `git diff agent_workflows/check_engine.py`:
    ```diff
    @@ -6247,6 +6264,12 @@ SCOPE_STALE_MOVED_TERMINAL = "moved-terminal"
     SCOPE_STALE_MOVED = "moved"
     SCOPE_STALE_VANISHED = "vanished"

    +SCOPE_STALE_SEVERITY: Dict[str, str] = {
    +    SCOPE_STALE_MOVED: "info",
    +    SCOPE_STALE_MOVED_TERMINAL: "error",
    +    SCOPE_STALE_VANISHED: "error",
    +}
    +
     _RECORDS_ARTIFACT_FACETS = (
         ".ipd.md",
         ".spec.md",
    @@ -6387,6 +6410,9 @@ def check_scope_path_target_stale(repo_root: Path) -> List[_core.Drift]:
                             str(path),
                             _SCOPE_PATH_TARGET_STALE_RULE,
                             detail,
    +                        severity=SCOPE_STALE_SEVERITY.get(
    +                            stale.classification, "error"
    +                        ),
                         ),
                         observed=observed,
                         required="Scope-Paths entries under .aw/records/ must exist at their declared path",
    ```
    Count of Drift constructions in check_scope_path_target_stale: exactly 1 found and stamped.

    Three negatives:
    1. Diff is confined to the check function, new mapping constant, and comment in RULE_REGISTRY. No changes inside stale_record_scope_paths:
    Command: `git diff agent_workflows/check_engine.py | grep -E "^@@" -A 1`
    Shows hunks at @@ -236,11 +236,28 @@, @@ -6247,6 +6264,12 @@, and @@ -6387,6 +6410,9 @@. Lines inside stale_record_scope_paths (6251-6325) are completely untouched.
    2. RULE_REGISTRY entry still reads "error":
    Command: `python3 -c 'from agent_workflows import check_engine; print(check_engine.RULE_REGISTRY["check.scope-path-target-stale"].severity)'`
    Output: `error`
    3. Emitted finding COUNT on a scratch fixture containing one entry of each classification is still 3 (nothing silenced):
    Output: `Emitted finding COUNT: 3`

    Enriched severities from scratch fixture:
    `Rule: check.scope-path-target-stale, Severity: error, Detail: Scope-Paths entry '.aw/records/plans/pending/20260901-test-01-tst001-target.ipd.md' is moved-terminal (resolved: .aw/records/plans/executed/20260901-test-01-tst001-target.ipd.md)`
    `Rule: check.scope-path-target-stale, Severity: info, Detail: Scope-Paths entry '.aw/records/specs/approved/20260901-spc001-01-spc001-target.spec.md' is moved (resolved: .aw/records/specs/to-review/20260901-spc001-01-spc001-target.spec.md)`
    `Rule: check.scope-path-target-stale, Severity: error, Detail: Scope-Paths entry '.aw/records/specs/approved/20260901-spc999-01-spc999-target.spec.md' is vanished`
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: PASTE the amended registry comment block. It must (a) still contain the existing prohibition on narrowing the reported set, quoted; (b) state that the registered tier is the fail-closed default and the evaluator stamps `info` for plain `moved`; (c) name `drift_exit_code`'s `info`-only exemption with the measured figures from V-01; and (d) cite `check.stale-index-missing` as the precedent. Confirm by diff that this item changed no executable line.
  - Observed evidence: PASS. Detailed evidence recorded below.
    Amended registry comment block:
    ```python
    # planstale 6h8j1r (backlog mlc6mj): a pending plan whose literal Scope-Paths entry under
    # .aw/records/ no longer exists at its declared path. Pure predicate reports three classifications:
    # moved-terminal (artifact moved to a retired status/path), moved (artifact moved to a non-retired
    # path), and vanished (artifact cannot be found). Registered `error` because a stale target makes
    # the plan unexecutable as written for moved-terminal and vanished, and because the registered
    # tier is the fail-closed default if an unclassified finding ever escapes the evaluator.
    # Evaluator check_scope_path_target_stale stamps `info` for plain `moved` (IPD guti33, backlog
    # 9xap30), so the severity split matches the runner's action split (moved-terminal and vanished
    # stop the work and stay `error`, while plain `moved` does not stop the work and is `info`),
    # while the reporting split deliberately does not.
    #
    # WHY `info` AND NOT `warning`: `artifact_core.drift_exit_code` exempts ONLY `info` (measured:
    # ['error'] -> 1, ['warning'] -> 1, ['info'] -> 0, [''] -> 1, [] -> 0), so `warning` fails the gate
    # identically to `error` and would still exit 1 on runnable plans. The exact in-tree precedent is
    # `check.stale-index-missing` directly above in this registry ("MISSING -> `info`, the ONLY non-failing
    # severity. `artifact_core.drift_exit_code` fails the gate for anything that is not `info`, so `warning`
    # here would still exit 1 on every fresh clone and every fresh worktree").
    #
    # Invariant is `""`: no catalog invariant in spec pqsx96 covers scope-target freshness, and
    # inventing one is out of scope.
    #
    # THE RULE REPORTS ALL THREE CLASSIFICATIONS, including plain `moved`, and its detail must name
    # the classification: the check's job is "this declared path is wrong, fix it", which is true of
    # all three, while the runner refuses only moved-terminal and vanished (F-8). Do not harmonize the
    # check down to the runner's subset. A plain `moved` finding is still REPORTED and still worth
    # fixing, it just does not set an exit code.
    "check.scope-path-target-stale": RuleSpec(
        "error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    ),
    ```
    Confirmation:
    (a) contains quoted prohibition: "Do not harmonize the check down to the runner's subset."
    (b) states registered tier is fail-closed default and evaluator stamps info for plain moved.
    (c) names drift_exit_code info-only exemption with measured figures (['error'] -> 1, ['warning'] -> 1, ['info'] -> 0, [''] -> 1, [] -> 0).
    (d) cites check.stale-index-missing directly above as precedent.
    Diff check: `git diff -U0 agent_workflows/check_engine.py` on this block modifies only comment lines (`# ...`), changing no executable code.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: PASTE the output of running the module alone with the defaults cleared so per-test counts are visible: `python3 -m pytest -o addopts="" tests/test_scope_path_target_stale.py -v`, showing every new test passing AND every pre-existing test passing (16 at review; state the count you observed rather than asserting this one), with `test_09_check_scope_path_target_stale` and `test_14_dispatch_moved_negative_reaches_launcher_and_check_reports` named in the output. Then demonstrate the tests are not vacuous: revert E-02's mapping temporarily (or stub the severity to `error` for `moved`), PASTE the resulting failure showing the `moved`-severity test failing, and restore. State that no test reads production source text, asserts a symbol census, or asserts a live-tree finding count.
  - Observed evidence: PASS. Detailed evidence recorded below.
    `python3 -m pytest -o addopts="" tests/test_scope_path_target_stale.py -v`:
    ```
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_10_dispatch_oc_host_refusal_moved_terminal PASSED [  4%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_02_predicate_moved_terminal_backlog PASSED [  9%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_07_predicate_grandfathered_scope_paths PASSED [ 14%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_13_dispatch_new_code_file_not_refused PASSED [ 19%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_04_predicate_vanished_records_path PASSED [ 23%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_12_dispatch_two_item_queue_run_queue PASSED [ 28%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_03_predicate_moved_non_retired_spec PASSED [ 33%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_01_predicate_moved_terminal_plan PASSED [ 38%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_05_predicate_non_records_path_ignored PASSED [ 42%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_06_predicate_glob_and_existing_dir_ignored PASSED [ 47%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_17_check_severity_plain_moved_info_and_exit_code_zero PASSED [ 52%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_21_check_all_three_classifications_reported_count_and_detail PASSED [ 57%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_15_predicate_non_artifact_basename_vanished_empty_resolved PASSED [ 61%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_08_predicate_legacy_spec_basename_fallback PASSED [ 66%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_09_check_scope_path_target_stale PASSED [ 71%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_16_dispatch_no_orphan_prompt_on_refusal PASSED [ 76%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_19_check_severity_vanished_error_and_exit_code_one PASSED [ 80%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_20_check_severity_mixed_tree_retains_exit_code_one PASSED [ 85%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_18_check_severity_moved_terminal_error_and_exit_code_one PASSED [ 90%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_14_dispatch_moved_negative_reaches_launcher_and_check_reports PASSED [ 95%]
    tests/test_scope_path_target_stale.py::ScopePathTargetStaleTests::test_11_dispatch_agy_host_refusal_moved_terminal PASSED [100%]
    ============================== 21 passed in 5.87s ==============================
    ```
    Observed test counts: 21 passed (16 pre-existing passed, 5 new passed).
    test_09_check_scope_path_target_stale and test_14_dispatch_moved_negative_reaches_launcher_and_check_reports both passed.

    Demonstration of non-vacuousness (stubbing severity of moved to 'error'):
    ```
    FAIL: test_17_check_severity_plain_moved_info_and_exit_code_zero (tests.test_scope_path_target_stale.ScopePathTargetStaleTests.test_17_check_severity_plain_moved_info_and_exit_code_zero)
    ----------------------------------------------------------------------
    Traceback (most recent call last):
      File "tests/test_scope_path_target_stale.py", line 707, in test_17_check_severity_plain_moved_info_and_exit_code_zero
        self.assertEqual(f.severity, "info")
        ~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^
    AssertionError: 'error' != 'info'
    - error
    + info
    ```
    No test reads production source text, asserts a symbol census, or asserts a live-tree finding count.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: PASTE `git diff -- .aw/records/specs/`. It must show ONLY the Section 5.7 paragraph gaining the severity split; the existing action-split sentences must appear unchanged in the context; the refusal-class table row for `scope_target_stale` must not appear in the diff; and no `- Status:` or other metadata line may appear in the diff. PASTE the LOCALE-INDEPENDENT dash probe (the `python3 -c` form E-06 specifies, NOT `grep -P '[\x{2013}\x{2014}]'`, which exits 2 and prints nothing under a C locale and so passes vacuously; F-14) showing no output, and show its exit status so a vacuous pass is distinguishable from a real one.
  - Observed evidence: PASS. Detailed evidence recorded below.
    `git diff -- .aw/records/specs/`:
    ```diff
    diff --git a/.aw/records/specs/approved/20260826-25kzda-01-25kzda-aw-run-deterministic-run-and-verify.spec.md b/.aw/records/specs/approved/20260826-25kzda-01-25kzda-aw-run-deterministic-run-and-verify.spec.md
    index 89516674e..ad6c7a3ed 100644
    --- a/.aw/records/specs/approved/20260826-25kzda-01-25kzda-aw-run-deterministic-run-and-verify.spec.md
    +++ b/.aw/records/specs/approved/20260826-25kzda-01-25kzda-aw-run-deterministic-run-and-verify.spec.md
    @@ -1441,7 +1441,7 @@ Run exit codes:
     | Dependency cycle | Shared predicate returns a cyclic component | Fail cycle members; cascade dependents; continue disconnected components | `dependency_cycle` |
     | Dependency not met | Required edge's target failed, stopped, was unsatisfied, or could not be met in this run | Skip without session; record and propagate root chain | `dependency_not_met` |

    -Only literal `.aw/records/` scope paths are checked because non-records paths (new code or test files) are legitimately absent before execution. The shared predicate (`check_engine.stale_record_scope_paths`) reports three classifications (`moved-terminal`, `moved`, and `vanished`), but the runner refuses only `moved-terminal` and `vanished`. A plain `moved` target (an artifact that merely changed status directory, such as an approved spec advancing to implementing) remains fully editable; refusing it would cause false refusals on runnable plans. `aw check` reports all three classifications so a maintainer can correct the declared path.
    +Only literal `.aw/records/` scope paths are checked because non-records paths (new code or test files) are legitimately absent before execution. The shared predicate (`check_engine.stale_record_scope_paths`) reports three classifications (`moved-terminal`, `moved`, and `vanished`), but the runner refuses only `moved-terminal` and `vanished`. A plain `moved` target (an artifact that merely changed status directory, such as an approved spec advancing to implementing) remains fully editable; refusing it would cause false refusals on runnable plans. `aw check` reports all three classifications so a maintainer can correct the declared path. `aw check` grades a plain `moved` at `info`, the advisory tier that does not set an exit code, while `moved-terminal` and `vanished` are graded `error`: a plain `moved` names a stale string on a plan that remains executable, so it must be visible without failing a gate.

     ### 5.8 Interactive and unattended parity

    ```
    Locale-independent dash probe:
    Command: `git diff -- .aw/records/specs/ | python3 -c "import sys; [print(i, repr(l)) for i, l in enumerate(sys.stdin, 1) if '\u2013' in l or '\u2014' in l]"; echo "probe rc=$?"`
    Output: `probe rc=0` (no output printed, exit 0)
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: PASTE the bare `python3 -m pytest` summary line AND its full `FAILED`/`ERROR` node-id list, then compare that SET against the set E-01 pasted at the base, naming any node id present now and absent then; only such a node id is blocking. Do NOT compare against `3312 passed` or any other count written in this plan: review measured the base at `2 failed, 3445 passed, 2 skipped` one day after authoring measured `3312 passed`, and a count comparison would manufacture a false regression. PASTE `python3 -m agent_workflows check all`'s exit code together with the per-severity breakdown of this rule's findings only (state the count at `info` and at `error`); do NOT paste or compare a total finding count. PASTE `python3 -m agent_workflows check plans`'s exit code and state that it equals V-01's measurement. PASTE `aw sanitize --agent; echo rc=$?` showing rc 0. PASTE the added `CHANGELOG.md` line and confirm it contains no em or en dash.
  - Observed evidence: PASS. Detailed evidence recorded below.
    Bare pytest summary line:
    `3564 passed, 2 skipped, 3 warnings in 146.28s (0:02:26)`
    FAILED/ERROR node-id list: set() (0 failing node ids)
    Comparison against E-01 base set: base set was set(), current set is set(), difference is empty.

    `python3 -m agent_workflows check all` exit code: 1
    `check.scope-path-target-stale` findings per-severity breakdown:
    {'info': 2, 'error': 2}
    - 2 findings at `info` (both plain moved)
    - 2 findings at `error` (both moved-terminal)

    `python3 -m agent_workflows check plans` exit code: 1 (equals V-01 measurement).

    `aw sanitize --agent; echo rc=$?`:
    `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["leak-scan"],"next":null}`
    `rc=0`

    Added `CHANGELOG.md` line:
    `- Changed: `aw check` now grades plain moved scope target findings as info rather than error, preventing false gate refusals on runnable plans while keeping moved-terminal and vanished at error.`
    Confirmed no em or en dash in CHANGELOG line via Python probe (exit 0).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan is NOT approved for execution by its own authoring. It is `to-review`; a human approval recorded through `aw ipd set approved guti33 --by-human --message ...` (or a `/plan-review` clearing it) is required before any execution begins, and no `- Readiness:` or `- Approval:` field is written here because both are outputs of steps this authoring did not perform.

EXECUTION CONTRACT. Begin with `aw ipd begin guti33 --actor <agent/model>`, which freezes the requirements and `Scope-Paths` above. Commit only the four declared paths, through `aw commit guti33 -- <paths>`; never `git add -A`, never `-a`, never `--no-verify`, and never push. This is a SHARED CHECKOUT: whatever stale entries E-01 re-derives belong to other agents' plans and must not be edited (the population turns over daily, so do not expect the plans F-01 names), and any uncommitted change to a path this plan did not declare belongs to someone else. Before each commit, verify the staged set with `git diff --cached --name-only` and unstage anything not yours with `git restore --staged <path>`.

TERMINAL TRANSITION. Do not claim done and do not move this plan to `.aw/records/plans/executed/` until `aw ipd lint --phase pre-transition` conforms AND every `V-*` above carries concrete pasted evidence, then finalize with `aw ipd finalize guti33`. The spec amendment in E-05 means the finalize scope reconciliation will see a declared `.spec.md` edit, which is expected and is why the file is declared. If the suite is not green at base, record the pre-existing failure's node id before changing anything rather than attributing it to this plan.

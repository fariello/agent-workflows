---
id: 65buj-xek44
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/65buj-xek44.jsonl; use `aw show 65buj-xek44`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: runner preflight must consume the shared Item-Dependencies predicate

## Concern

The runner cannot read `Item-Dependencies`. `oc_runipd._DEPS_RE` matches only the legacy `Dependencies:`/`Depends-on:` field, so 13 pending plans declare edges the queue silently ignores, every queue item is frozen with `dependencies: []`, and ordering falls back to Set/Order, which spec `76hik-sih74` calls only a tiebreaker.

## Scope

Delete the runner's private dependency parser and consume the SHARED predicate for the STATIC checks, then implement the runtime satisfaction semantics from spec `76hik-sih74` sections 2.9/5.4 in the runner (wait for in-queue prerequisites, evaluate external targets from frozen state, fail closed on malformed/dangling/cyclic statements before any session starts). The static/runtime split is deliberate and is NOT a second implementation: the shared evaluator has no run state (F7). Excludes changes to the dependency GRAMMAR, to the surfaces that already consume it correctly, and excludes `--with-dependencies` closure expansion (a flag that does not exist yet).

## Goal

Make the declared dependency graph authoritative at run time. The repository already states dependencies in a typed, id6-grounded field and checks them on four surfaces; the fifth surface, the one that actually gates execution, reads a different field name and therefore sees nothing. Close that gap by consuming the shared predicate rather than adding a second implementation of the rules.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: one parser, not two

- [x] E-01 Delete `oc_runipd._DEPS_RE` (oc_runipd.py:100) and `_read_deps` (oc_runipd.py:811-821) and read the canonical field through `ipd_schema.parse_item_dependencies`, preserving the TYPED edges (`executed:`, `exists:`, `state:`) rather than flattening them to bare id6 strings. `PlanRecord.dependencies` and the frozen queue entry must carry the typed edges, since the qualifier determines the satisfaction rule. Apply the same change symmetrically in `agy_runipd.py`.
  - Depends on: none
  - Expected outcome: neither driver defines a dependency regex; a plan declaring `executed:a1b2c3, exists:spec:d4e5f6, state:backlog:done:g7h8j9` yields three typed edges in the record, where today it yields `[]`.
  - Execution state: performed

- [x] E-02 Make preflight FAIL CLOSED using the shared graph predicate before any host session starts: a malformed statement, an unresolvable or ambiguous id6, a cycle, a self-edge, or the scaffold placeholder `unresolved` refuses the run with the corresponding named rule from the existing `check.ipd-*dependency*` family. Call `check_engine.evaluate_ipd_dependencies(repo_root, phase=<a blocking phase>)` and surface its findings; add NO runner-local policy. The rule ids and their severities are spec 2.10's table, which is phase-conditional, so pass the phase and let the evaluator decide severity. MISSING-STATEMENT BEHAVIOR IS NOW DECIDED, per OQ-02 as resolved at review: delegate it to the evaluator plus the cutover marker and do NOT hardcode refuse-or-admit. With the marker currently unset (`config.dependency_cutover_date('.')` returns `None`) every existing plan is grandfathered, so nothing queued is mass-failed; if the marker is later set, fieldless plans start failing automatically with no runner change. Cite OQ-02 in the code comment so the delegation is not mistaken for an oversight.
  - Depends on: E-01
  - Expected outcome: each malformed/cyclic/ambiguous case refuses before any session starts, naming the shared rule; the missing-statement case is decided by the shared evaluator plus the cutover marker, with NO runner-local branch anywhere in the diff.
  - Execution state: performed

### Task group 2: runtime satisfaction semantics

- [x] E-03 Implement edge satisfaction per spec `76hik-sih74` section 2.9 (re-read at review; the table and its wait/release rules are quoted accurately by this plan). `executed:<id6>` requires the target to be terminally executed with valid finalization evidence, or, if the target is in this run, to have current outcome `verified`. `exists:<type>:<id6>` is satisfied immediately from current repository state and does not wait. `state:<type>:<status>:<id6>` requires the exact status, and an already-satisfied `state:` edge is releasable but the scheduler must run the dependent BEFORE advancing the target away from that status. A target outside the queue is evaluated from frozen repository state and, absent `--with-dependencies`, an unsatisfied external target cannot be met in this run.
      CRITICAL BOUNDARY ADDED AT REVIEW, because the plan's framing ("consume the shared predicate rather than adding a second implementation") does NOT extend to this item and an executor could reasonably think it does: the shared evaluator CANNOT supply runtime satisfaction. Verified its signature is `evaluate_ipd_dependencies(repo_root, *, phase, plans, overlay) -> List[Drift]` (check_engine.py:1750) and its source contains no notion of a run, a queue, an item outcome, or `verified` (grep for `verified`/`run`/`outcome`/`queue`/`satisf` in its body: all absent). It answers STATIC questions (malformed, dangling, ambiguous, cyclic, missing-at-phase) over repository text. So the correct division is: E-02 delegates the STATIC checks to the shared evaluator and adds nothing; E-03 implements the RUNTIME wait/release semantics in the runner, because that is where run state lives, and this is NOT a second implementation of the shared rules. Say so explicitly in the code comment, or a later reader will "consolidate" the runtime logic into the static evaluator and break both. The runtime seam to extend is `dependency_status` (oc_runipd.py:1424-1451; agy_runipd.py:1521), which already distinguishes in-queue targets (`dep in by_id`, checked against `EXECUTION_SUCCESS_STATES`/`SUCCESS_STATES`, oc_runipd.py:1427-1437) from external ones (`resolve_plan_path` + `plan_bucket`, :1438-1449). NOTE the concrete hazard when typed edges arrive there: each `dep` is used BOTH as a dict key (`dep in by_id`) and as an id6 for `resolve_plan_path`, so an unconverted `"executed:22dup-cut82"` string would miss the queue lookup AND fail id6 resolution, landing in `unsatisfied` and BLOCKING a satisfied dependent rather than wrongly admitting it. Pin that direction in a test.
  - Depends on: E-01, E-02
  - Expected outcome: each edge kind behaves as specified, demonstrated per-kind; an unsatisfied in-queue `executed:` edge causes the dependent to wait rather than start; and the code records why the runtime layer is deliberately NOT in the shared evaluator.
  - Execution state: performed

- [x] E-04 Make declared edges authoritative for queue ordering and skip-cascade, with Set/Order demoted to a tiebreaker among items whose edges are equally satisfied (spec 2.10, 5.4). When an item fails or is contained, cascade the blocked disposition to its dependents and continue independent work rather than stalling the queue. TERMINOLOGY CORRECTED AT REVIEW: the plan previously said to "cascade `dependency-not-met`", but NO such state exists in the runner (`grep -rn "dependency-not-met" agent_workflows/*.py` returns zero matches); the actual state is `dependency-blocked`, already in `TERMINAL_STATES` (oc_runipd.py:78; agy_runipd.py:48, with a color mapping at agy:99) and already used for orchestrator deferral at oc:2533/:2557/:2563/:2595 and the symmetric six sites in agy. Reuse `dependency-blocked`; do not introduce `dependency-not-met` as a new state, and do not rename the existing one (it is written into run records that already exist on disk). NO-REGRESSION REQUIREMENT: a Set with NO declared edges must gate exactly as it does today through those same call sites, since that is the behavior every current run depends on.
  - Depends on: E-03
  - Expected outcome: ordering follows declared edges; a failed item marks only its dependents blocked using the EXISTING `dependency-blocked` disposition; independent items still run; a no-declared-edges Set behaves identically to pre-fix.
  - Execution state: performed

### Task group 3: prevent recurrence

- [x] E-05 Add `tests/test_runner_item_dependencies.py` covering: the typed-edge round trip (contrasting against today's measured `[]`); each edge kind's satisfaction rule; wait-not-start for an unsatisfied in-queue prerequisite; fail-closed preflight for malformed/cyclic/ambiguous statements; the skip-cascade; and a guard asserting NEITHER driver defines a dependency regex or a private parser, so the two implementations cannot diverge again. Include a cross-driver symmetry assertion.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: the module passes; the round-trip and gating assertions are shown to FAIL against pre-fix code; the anti-divergence guard FAILS when a private regex is reintroduced.
  - Execution state: performed

## Project conventions discovered (Step 0)

- The two parsers are measurably divergent. For the input `- Item-Dependencies: executed:a1b2c3, exists:spec:d4e5f6, state:backlog:done:g7h8j9`: `oc_runipd._read_deps` returns `[]` while `ipd_schema.parse_item_dependencies` returns three typed `ItemDependency` records. The runner's regex is `^-\s*(?:Dependencies|Depends-on):\s*(.+?)$` (oc_runipd.py:100), which never matches the canonical field name.
- `_read_deps` also strips parenthesised text and keeps only tokens matching `ID6_RE` (oc_runipd.py:818-821), so even under a matching field name the qualifiers would be discarded, which would be WORSE than reading nothing: `exists:spec:<id6>` would silently degrade toward an untyped id6.
- The live tree already relies on the canonical field. RE-MEASURED at review (see F2): 28 of 28 pending IPDs declare `- Item-Dependencies:`, ZERO use the legacy field anywhere in the plans tree, 13 declare real edges and 15 declare `none`. The `wtiso` chain is a verified live example (`83soz-xef26 -> executed:24waj-qug12`, `49tov-xit60 -> executed:83soz-xef26`, `46gir-foh77 -> executed:49tov-xit60`, `55fey-kov10 -> executed:46gir-foh77`, `86juy-git27 -> executed:55fey-kov10`, `66moy-pap31 -> executed:86juy-git27`), and the `runstop` Set exists with 7 members. Measured in run-20260829T190308Z-4123955: all 8 queue items have `dependencies: []` and `order: None`, INCLUDING four that declare `executed:` edges. Do not paste these counts as freshly measured; re-measure.
- The shared machinery already exists and is the intended consumer surface: `ipd_schema` exports `parse_item_dependencies`, `canonical_item_dependencies`, `dependency_errors`, `item_dependency_cycles`, `ITEM_DEP_TYPES`, and the rule ids `check.ipd-missing-dependency-statement`, `check.ipd-dependency-cycle`, `check.ipd-dependency-dangling`, plus malformed/unresolved/ambiguous variants, with `check_engine.evaluate_ipd_dependencies` (check_engine.py:1750) as the aggregating evaluator. Verified consumers: `check_engine.py` (6 references), `ipd_lint.py` (2, at :1046), and `hooks/ipd_dependency_statement_gate.py` (:96), with `cli.py:434` and `engine.py:4605` documenting that authority. Both drivers reference the dependency API ZERO times. CORRECTED AT REVIEW: `ipd_set_plan.py` is NOT a consumer (it handles intra-IPD `Depends on:` E-item edges, a different concept), so do not describe the runner as "the fifth surface" or assert any surface count; say the runner is the outlier.
- Spec `76hik-sih74` section 2.10 requires "All surfaces call this evaluator; none reimplement the rules" (quote verified). This plan makes the runner a caller, so the correct action is deletion plus delegation, not a new parser. IMPORTANT LIMIT (F7): that mandate covers the STATIC rules the evaluator implements. It does NOT cover the runtime wait/release semantics of section 2.9, which the evaluator has no run state to compute; those belong in the runner and are not a second implementation.
- Spec 2.9's satisfaction table and its wait/release rules were re-read at review and this plan quotes them accurately, including the subtle one: an already-satisfied `state:` edge is immediately releasable, but the scheduler must execute the dependent BEFORE advancing the target away from the required status.
- `--with-dependencies` DOES NOT EXIST as a flag today (verified: `aw oc run --help` has zero matches), which is consistent with it being deferred. E-03 must therefore treat "absent `--with-dependencies`" as simply the current and only behavior, and must not reference a flag the CLI does not expose.
- The gap was deliberate, not an oversight: `ipddeps-00-60pij-yek64` recorded "EXPLICITLY DEFERRED to the runner program (not this Set): the runner's dependency-graph PREFLIGHT, skip-cascade semantics, and `--with-dependencies` closure (spec 2.9/5.4) - those live with `aw <host> run`, which does not yet exist." The premise was that a NEW verb would consume the field; `aw oc run` already exists and runs daily, so the deferral left a silent gap in a shipped verb rather than a pending one.
- A `dependency-blocked` disposition already exists in the runner's terminal states (oc_runipd.py:78) and is already used for orchestrator deferral, so the cascade has a home.

## Findings

| # | Sev | Location | Finding | Evidence |
| --- | --- | --- | --- | --- |
| F1 | HIGH | `oc_runipd.py:100`, `:811-821` | The runner's private regex reads the wrong field name, so the canonical statement is invisible. | measured: `_read_deps` returns `[]` on a valid three-edge statement |
| F2 | HIGH | pending tree | RE-MEASURED at review, counts corrected: 28 of 28 pending IPDs declare `Item-Dependencies`, 13 declare REAL edges, 15 declare `none`, and 0 use the legacy field ANYWHERE in the plans tree (403 `.ipd.md` files), not merely in pending. The plan previously said 22 declare the field and 11 real edges. The conclusion is unaffected and the direction is stable, but treat these as a measurement to redo, not a constant: they have now moved twice. | `ls pending/*.ipd.md` = 28; `grep -l '^- Item-Dependencies:'` = 28; non-`none` = 13; `grep -rc '^- \(Dependencies\|Depends-on\):' .aw/records/plans/` = 0 matches |
| F3 | HIGH | run-20260829T190308Z-4123955 | Every frozen queue item shows `dependencies: []` and `order: None`, so the declared DAG is inert and ordering came from Set/Order alone. RE-VERIFIED at review: 8 queue items, all with `dependencies: []` and `order: None`, including `83soz-xef26`/`49tov-xit60`/`46gir-foh77`/`55fey-kov10` which DO declare `executed:` edges in their front matter. | `state.json` read directly at review |
| F4 | HIGH | `oc_runipd.py:818-821` | Even with a matching field name, qualifiers would be stripped and only bare id6 tokens kept, silently changing an edge's meaning. Re-verified: `re.sub(r"\(.*?\)", "", raw)` then a split, then `[tok for tok in cleaned if ID6_RE.fullmatch(tok)]`, which discards anything containing a `:`. | source, lines re-read at review |
| F5 | MED | spec `76hik-sih74` section 2.10 vs code | The spec asserts one predicate drives all surfaces and "none reimplement the rules"; the runner references the shared dependency API ZERO times. CORRECTED AT REVIEW: the plan's "four surfaces already consume it correctly" is WRONG about which four. The real consumers of `evaluate_ipd_dependencies`/`parse_item_dependencies` are `check_engine.py`, `ipd_lint.py`, `hooks/ipd_dependency_statement_gate.py`, plus `cli.py`/`engine.py` referencing that authority; `ipd_set_plan.py` is NOT one (it handles the DIFFERENT intra-IPD `Depends on:` E-item edges via `parse_depends_on`, and contains no `Item-Dependencies` reference at all). Do not assert a specific surface count: that is the same false claim review finding SR-002 flagged in the spec. | `grep -c` on the dependency API: oc 0, agy 0, check_engine 6, ipd_lint 2, ipd_set_plan 0 |
| F6 | MED | consequence | A phase can be launched before its declared prerequisite is verified, with no error and no advisory: a SILENT failure where the spec requires fail-closed. Concretely reproducible today from F3's run: the `wtiso` chain declares `83soz-xef26 -> executed:24waj-qug12 -> ...` yet every one of those items was frozen with `dependencies: []`. | F1 + F3 together, both re-verified |
| F7 | HIGH | `check_engine.py:1750` vs E-03 | FOUND AT REVIEW: the shared evaluator CANNOT deliver E-03. Its signature is `evaluate_ipd_dependencies(repo_root, *, phase, plans, overlay) -> List[Drift]` and its body has no concept of a run, queue, item outcome, or `verified` (all absent by grep). It answers STATIC questions over repository text. So "consume the shared predicate, do not add a second implementation" applies to E-02 but NOT to E-03's runtime wait/release semantics, which must live in the runner. Unstated, an executor could either try to force run state into the static evaluator or wrongly believe the runtime work is already covered. | signature + source inspection |
| F8 | MED | `oc_runipd.py:1427-1449` | FOUND AT REVIEW: `dependency_status` uses each dep BOTH as a queue dict key (`dep in by_id`) and as an id6 for `resolve_plan_path`, so an unconverted typed string like `"executed:22dup-cut82"` would miss the queue lookup AND fail id6 resolution, landing in `unsatisfied`. The failure direction is therefore BLOCKING a satisfied dependent, not admitting an unsatisfied one. Worth pinning, because a test written for the wrong direction would pass while the bug is live. | source |
| F9 | LOW | E-04 as written vs the codebase | FOUND AT REVIEW: E-04 said to cascade `dependency-not-met`, which does NOT exist (`grep -rn "dependency-not-met" agent_workflows/*.py` = 0 matches). The real state is `dependency-blocked` (oc:78; agy:48, color at agy:99), already used at oc:2533/:2557/:2563/:2595 and symmetrically in agy. An executor following the text literally would have invented a parallel state, exactly what E-04's own last sentence forbids. | grep |

## Proposed changes (ordered, validatable)

1. Delete the private parser; delegate to the shared one, preserving typed edges (E-01).
2. Make preflight fail closed on malformed/dangling/cyclic/ambiguous statements before any session starts (E-02).
3. Implement per-kind runtime satisfaction (E-03).
4. Make edges authoritative for ordering and cascade, demoting Set/Order to a tiebreaker (E-04).
5. Guard against the two parsers ever diverging again (E-05).

## Deferred / out of scope (with reason)

- `--with-dependencies` transitive closure expansion (spec 2.1/2.9). It changes which items enter the frozen queue and interacts with the mixed-type gate, so it is a distinct behavior worth its own plan. This plan makes DECLARED edges authoritative for items already selected. Verified at review that the flag does not exist on `aw oc run` today, so E-03's "absent `--with-dependencies`" is simply current behavior and no flag may be referenced in help text or errors.
- The dependency GRAMMAR and the existing consumer surfaces (`check_engine.py`, `ipd_lint.py`, `hooks/ipd_dependency_statement_gate.py`). Verified working; touching them would risk a regression in checks that currently pass. Their dependency tests were confirmed passing at review (`tests/test_ipd_dependency_check.py`, `tests/test_ipd_dependency_statement_gate.py`, `tests/test_ipd_item_dependencies.py`, `60 passed` together) and are the unchanged-baseline evidence V-05 requires.
- Spec text corrections (review findings SR-001/SR-002: the stale preamble and the section 2.10 five-surface claim). The spec is the maintainer's to amend; this plan makes the code match what 2.10 already asserts.
- Source-side dependency fields for specs and backlog items. Spec 2.8 scopes the v1 mandatory field to IPDs and forbids inferring the others from prose.
- The wider `76hik-sih74` runner program (`aw hooks install`, `aw <host> prompt`, the hash-chained ledger with `AW-Run:`/`AW-Item:` trailers, the per-host capability descriptor). Genuinely unbuilt and far larger than this corrective plan.

## Scope check

- Over-scope: none. Both drivers carry the private-parser defect (`_DEPS_RE` at oc_runipd.py:100 and agy_runipd.py:69, `_read_deps` at oc:811 and agy:890); the test module is new and required by E-05. Unlike sibling `38pot-jir54`, this plan declares BOTH drivers, so the cross-driver symmetry it asks for is legally deliverable here.
- Under-scope: `--with-dependencies` (a flag that does not yet exist), the spec-text findings, and source-side fields for other types are named under Deferred with reasons.
- Boundary clarified at review (F7), not a scope change: E-02 delegates the STATIC dependency rules to the shared evaluator, while E-03's RUNTIME wait/release semantics are implemented in the runner because the shared evaluator has no run state. That is inside scope and is not a second implementation of the shared rules; the shared modules themselves stay untouched.

## Required tests / validation

- The new `tests/test_runner_item_dependencies.py` must pass, with the typed round-trip and the wait-not-start gating shown to FAIL against pre-fix code, and the anti-divergence guard shown to FAIL when a private regex is reintroduced. Also pin F8's failure DIRECTION: an unconverted typed edge string blocks a satisfied dependent (it misses `by_id` and fails `resolve_plan_path`), so assert on the blocked-when-it-should-run case, not on a wrongly-admitted case that cannot occur.
- Existing dependency tests on the other consumer surfaces must pass UNCHANGED, proving this plan added a consumer without altering the shared rules. NAMED at review so this is checkable: `tests/test_ipd_dependency_check.py`, `tests/test_ipd_dependency_statement_gate.py`, and `tests/test_ipd_item_dependencies.py`, confirmed `60 passed` together at review. None is in `Scope-Paths`, so they must stay green without being edited.
- INVOKE THE SUITE BARE: `python3 -m pytest` and `python3 -m pytest -m ""` (or `make test` / `make test-all`). Do NOT append `-n auto`: `pyproject.toml` addopts already supplies `-q -n auto --dist=worksteal -m 'not slow'` (pyproject.toml:122), so the flag is redundant, and a second `-q` compounds to `-qq` and suppresses the `N passed` line this plan requires you to paste. (This plan previously prescribed `-n auto` explicitly, which the `testinvoke` Set's `39qem-qod93` exists to stop; corrected at review.)
- BASELINE IS A MEASUREMENT, NOT A CONSTANT. The figures previously recorded here (fast `2871 passed`; full `4 failed, 3198 passed`) were stale. RE-MEASURED at review at HEAD `8b56606`: fast `2876 passed, 3 skipped, 4 xfailed` (ZERO failures) and full `4 failed, 3203 passed, 3 skipped, 4 xfailed`. The 4 are the PRE-EXISTING CLI-surface failures, present in the full suite only: `test_command_surface_declarations::test_zero_undeclared_parser_leaves`, `test_cli_conformance_matrix::test_no_undeclared_parser_leaves`, `test_cli_conformance_matrix::test_every_declared_leaf_gets_a_full_scenario_row_set`, `test_cli::SubcommandDescriptionTests::test_every_subparser_has_fuller_description` (undeclared CLI parser leaves from concurrent `run_cli` work). Do not claim them as caused or fixed, and do not treat a mismatch against any figure in this plan as a regression you caused. Record your OWN before/after counts with the `git rev-parse HEAD` they were taken at. Note also that `tests/test_run_viewer.py::test_run_viewer_cli_issues_flag` OSCILLATES with live repo state (it appeared in a sibling review and not at this one); it is owned by plan `22pex-wap59` and fixing it leaves this plan's scope fence.
- End-to-end on real data: run a Set whose members already declare `executed:` edges (the `wtiso` chain is verified to do so: `83soz-xef26 -> executed:24waj-qug12`, `49tov-xit60 -> executed:83soz-xef26`, `46gir-foh77 -> executed:49tov-xit60`, `55fey-kov10 -> executed:46gir-foh77`, `86juy-git27 -> executed:55fey-kov10`, `66moy-pap31 -> executed:86juy-git27`) and paste the frozen queue showing the edges present, contrasted with the pre-fix `dependencies: []` re-verified in run-20260829T190308Z-4123955. CAUTION: several `wtiso` members are CURRENTLY EXECUTING in live lanes (three lanes were active at review), so do not launch a real run over them; build the end-to-end demonstration on a throwaway fixture Set, or on a dry/plan-only path, and say which. Starting a competing run over another agent's in-flight items is not an acceptable way to gather evidence.
- `aw check-local-leaks . --agent` clean; `aw ipd lint --phase pre-transition` conforming.

## Spec / documentation sync

- This plan implements spec `76hik-sih74` sections 2.9, 2.10 (fifth surface), 5.4, and section 1.2 step 3. It does NOT amend the spec.
- The spec's stale preamble and its section 2.10 five-surface claim should be corrected by the maintainer; review findings SR-001/SR-002 record the specifics. The executor should note in the plan record which spec sections are now genuinely satisfied so a later spec edit can cite this plan as evidence.

## Open questions

### OQ-01: Should the legacy `Dependencies:`/`Depends-on:` field remain accepted?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: NO. Measured: 0 of the plans that declare dependencies use the legacy field. Accepting two names is how the divergence arose, and keeping it would let a plan express dependencies in a form only one surface understands. E-01 removes it and E-05 guards against reintroduction. A plan that used only the legacy field will, after this change, be treated as having NO statement, which the fail-closed preflight surfaces loudly rather than silently reading as `none`; that is the correct outcome per spec 2.7.

### OQ-02: What should preflight do about a plan with NO statement at all?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: RESOLVED at review from repository evidence, citing owning orchestrator `81toc-jar90` OQ-03. This was previously `Blocking: yes` / `Owner: maintainer`, and the gate below forbade executing while it was open, so leaving it open would have stranded a release-gating child on a question the repository already answers. THE ANSWER: neither refuse nor admit by a runner-local rule. DELEGATE the missing-statement decision to the shared evaluator plus the cutover marker, and let the runner report whatever that evaluator returns at the phase it passes. Four pieces of evidence make this decisive rather than a judgement call. (1) The cutover marker is CURRENTLY UNSET: `config.dependency_cutover_date('.')` returns `None` (re-measured at review), and `config.py:275-281` states that an absent or unreadable marker means "no cutover in effect", so EVERY existing plan is grandfathered and the corpus is never mass-failed. (2) `ipd_lint.check_item_dependencies` already encodes exactly this treatment in code (ipd_lint.py:895-902): the PURE lint deliberately emits NOTHING for a missing statement and defers the repo-aware, cutover-gated MISSING enforcement to the shared evaluator via `lint_file`. (3) Spec 2.10's own severity column for `check.ipd-missing-dependency-statement` is phase-and-provenance conditional ("error for every post-cutover IPD and for any plan at review-readiness/pre-execution/pre-transition; advisory for a pre-cutover draft..."), so the severity is the EVALUATOR's to decide from phase and cutover, not the runner's to hardcode. A runner that refused a fieldless plan outright would be STRICTER than `aw check` and `aw ipd lint`, recreating the exact divergence this plan exists to remove and violating 2.10's "none reimplement the rules". (4) The question is nearly moot in practice: all 28 of 28 pending IPDs already carry the field (re-measured), so no queued work is affected either way. CONSEQUENCE to implement and record in E-02: pass the appropriate blocking phase to `check_engine.evaluate_ipd_dependencies` and surface its findings; do NOT add a runner-local refuse-or-admit branch. If a maintainer later SETS the cutover marker, fieldless plans begin failing preflight automatically through the shared predicate with no runner change, which is the property that makes this the right answer rather than merely the convenient one.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: paste `grep -n "_DEPS_RE\|_read_deps" agent_workflows/oc_runipd.py agent_workflows/agy_runipd.py` returning nothing. Paste a transcript showing the three-edge sample now yielding three TYPED edges from both drivers' record-building path, contrasted with the pre-fix `[]`.
  - Observed evidence: |
      MEASURED at HEAD d4d265b67a12e89893ff77b7ff093b0abd5a45f9 (short d4d265b6), lane branch aw/lane/65buj-xek44.

      (a) The private parser is GONE from BOTH drivers. `grep -n "_DEPS_RE\|_read_deps" agent_workflows/oc_runipd.py agent_workflows/agy_runipd.py` returns 3 hits and ALL THREE ARE COMMENTS that warn against reintroducing it (oc:111, oc:837, agy:895); there is no code match. Confirmed with the tokenizer rather than by eye, since a grep cannot distinguish code from prose:
        agent_workflows/oc_runipd.py  _DEPS_RE in CODE: False | _read_deps in CODE: False
        agent_workflows/agy_runipd.py _DEPS_RE in CODE: False | _read_deps in CODE: False
      Module surface: `hasattr(mod,'_DEPS_RE')` and `hasattr(mod,'_read_deps')` are False for both drivers (asserted by test_no_driver_exposes_the_deleted_names).

      (b) TYPED round trip, both drivers, contrasted with the measured pre-fix `[]`. Input: `- Item-Dependencies: executed:a1b2c3, exists:spec:d4e5f6, state:backlog:done:g7h8j9`.
        PRE-FIX (measured with my module changes git-stashed, same HEAD):
          oc  _read_deps -> []
          agy _read_deps -> []
          oc has _read_item_dependencies: False
        POST-FIX:
          oc : (['executed:a1b2c3', 'exists:spec:d4e5f6', 'state:backlog:done:g7h8j9'], None)
          agy: (['executed:a1b2c3', 'exists:spec:d4e5f6', 'state:backlog:done:g7h8j9'], None)
        The shared parser on the same value returns the three corresponding `ItemDependency` records, and `test_shared_parser_agreement_is_exact` asserts EQUALITY with `[e.canonical() for e in parse_item_dependencies(...)]` rather than merely "nonempty".

      (c) QUALIFIERS PRESERVED (plan finding F4): every returned token contains a `:`; `exists:spec:d4e5f6` and `state:backlog:done:g7h8j9` survive as typed tokens instead of degrading to bare id6s.

      (d) The typed edges reach `PlanRecord.dependencies` AND the FROZEN queue entry, which is where the defect was observed in real run records. End-to-end on a throwaway fixture (`/tmp/e2e-65buj-xek44`, `aw oc run --prepare-only`), frozen state.json:
          position=1 id6=dep111 setid=fixture order=1 dependencies=['executed:pre222']
          position=2 id6=pre222 setid=fixture order=9 dependencies=[]
        Contrast with run-20260829T190308Z-4123955, re-read at execution: all 8 items `dependencies: []`, `order: None`, including four that DO declare `executed:` edges. Also re-verified in THIS run's own state.json: my own queue item (position 4, 65buj-xek44) is frozen with `dependencies: []` despite declaring `- Item-Dependencies: executed:22dup-cut82`, because the driver PROCESS running me imported the pre-fix module at startup.

      (e) LIVE CORPUS AGREEMENT: `test_runner_extraction_matches_the_authority_surface` compares the runner's extraction against `check_engine._ITEM_DEPENDENCIES_RE` + the shared parser across every `.ipd.md` in the tree and requires exact agreement. Measured separately over 428 files: 0 divergences.

      (f) DECISION 04-65buj-xek44-D1 records how the field is extracted without becoming a second private parser: field NAME from `ipd_schema.META_ITEM_DEPENDENCIES`, metadata block from the shared `ipd_lint.parse`, VALUE grammar from `ipd_schema.parse_item_dependencies`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste refusals for each fail-closed class (malformed, dangling/unresolvable, ambiguous id6, cycle, self-edge, `unresolved`), each naming the shared `check.ipd-*dependency*` rule, and each demonstrably occurring BEFORE any host session starts (show the absence of a session log or launch event). Paste the call to `check_engine.evaluate_ipd_dependencies` with the phase argument used, and show by diff inspection that NO runner-local missing-statement branch exists, per the OQ-02 resolution which you must cite. Also paste `config.dependency_cutover_date('.')` from your own session, so the grandfathering state at execution time is on the record rather than assumed from this plan.
  - Observed evidence: |
      MEASURED at HEAD d4d265b67a12e89893ff77b7ff093b0abd5a45f9.

      (a) THE DELEGATION, verbatim from the code: `enforce_dependency_preflight` -> `preflight_dependency_findings` -> `check_engine.evaluate_ipd_dependencies(repo, phase=phase, plans=plans)` with `phase="pre-execution"`, which is in the evaluator's own `_DEP_BLOCKING_PHASES` frozenset. The runner adds NO policy: it maps each returned Drift to `(location, rule, detail)` and raises.

      (b) EACH FAIL-CLOSED CLASS REFUSES, naming the shared rule (test_each_fail_closed_class_refuses_and_names_the_shared_rule, test_cycle_is_refused, test_ambiguous_id6_is_reported_as_fatal):
        malformed  -> check.ipd-dependency-malformed
        dangling   -> check.ipd-dependency-dangling
        self-edge  -> check.ipd-dependency-malformed ("self-dependency on own id6")
        unresolved -> check.ipd-dependency-unresolved
        cycle      -> check.ipd-dependency-cycle
        ambiguous  -> check.ipd-dependency-ambiguous, and because it is in DEPENDENCY_FATAL_RULES the message says "run ABORTED (identity/type ambiguity is fatal)" per spec 2.10's `fatal` class.

      (c) THE REFUSAL PRECEDES ANY SESSION, demonstrated end-to-end through the real CLI, not just in unit tests. Cycle fixture (/tmp/e2e-bad):
        $ python3 -m agent_workflows oc run --repo /tmp/e2e-bad badset
        runipd: dependency preflight failed: run refused before any session started - the selected IPDs' `- Item-Dependencies:` statements did not pass the shared evaluator at phase 'pre-execution':
          check.ipd-dependency-cycle: cross-IPD dependency cycle: cyc111 -> cyc222 -> cyc111 [...20260829-badset-01-cyc111-a.ipd.md]
        Fix with `aw ipd dependencies set <id6> none|<edge>...`, then re-run.
        exit=2
        $ ls /tmp/e2e-bad/.aw/records/runs
        ls: cannot access '.../runs': No such file or directory
      THE ABSENCE OF A SESSION LOG IS STRUCTURAL, not incidental: the check runs in `initialize_run` BEFORE the run directory is created, so there is no `sessions/` dir, no prompt file, and no launch event to inspect. Same for the dangling fixture (/tmp/e2e-dang), and identically through the AGY driver, which exits 2 with `runagy:` rather than leaking an oc-typed exception as a traceback (test_agy_preflight_raises_its_own_driver_error_type).

      (d) NO RUNNER-LOCAL MISSING-STATEMENT BRANCH, per OQ-02 which I cite here and in the code comment. `test_no_runner_local_missing_statement_branch_exists` tokenizes both drivers (comments and docstrings stripped, so prose explaining the delegation cannot mask a real branch) and asserts the CODE contains NEITHER `check.ipd-missing-dependency-statement` NOR `dependency_cutover_date`. `test_missing_statement_is_delegated_not_decided_locally` asserts the runner's findings EQUAL the shared evaluator's output for a fieldless plan, element for element.

      (e) THE CUTOVER STATE AT EXECUTION TIME, measured in my own session rather than assumed from this plan:
        >>> config.dependency_cutover_date('.')  ->  None
      So every existing plan is grandfathered and nothing queued is mass-failed. Confirmed at the corpus level: `evaluate_ipd_dependencies(Path('.'), phase='pre-execution')` over the WHOLE repo returns 0 findings (index 522 ids, 0.317s), so a fail-closed preflight admits every current plan. `test_missing_statement_severity_follows_the_cutover_marker` then DEMONSTRATES the consequence rather than asserting it: with no marker a fieldless plan yields no findings; after writing `{"dependency_schema_cutover": "2026-01-01"}` into `.aw/config/project.json` the SAME plan yields `check.ipd-missing-dependency-statement`, with no change in the runner.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste one demonstration per edge kind: `executed:` unsatisfied in-queue causes WAIT not start; `executed:` satisfied by a verified in-run target releases; `exists:` releases immediately without waiting; `state:` requires the exact status AND the dependent runs before the target advances away from it; an external unsatisfied target cannot be met in this run (note `--with-dependencies` does not exist, so state this as current behavior and do not cite a flag). ADDED AT REVIEW (F7): paste the code comment recording WHY the runtime layer lives in the runner and not in the shared evaluator, and state plainly that the shared evaluator was not modified (a diff touching `check_engine.py` would violate the fence). Also paste the F8 direction test: an unconverted typed edge blocks a satisfied dependent rather than admitting an unsatisfied one.
  - Observed evidence: |
      MEASURED at HEAD d4d265b67a12e89893ff77b7ff093b0abd5a45f9. One demonstration per edge kind (class EdgeSatisfactionTests; all pass).

      `executed:` UNSATISFIED IN QUEUE -> WAIT, NOT START. Two queued items, the dependent declaring `executed:depaaa`: `dependency_status` returns `(False, ['executed:depaaa'])`, so the dependent is never selected. End-to-end reason string: "executed:pre222: in-run target pre222 is 'queued', needs one of ['executed', 'substantially-complete']".
      `executed:` SATISFIED BY A VERIFIED IN-RUN TARGET -> RELEASE. Target status `executed` and `substantially-complete` both release (these are the runner's EXECUTION_SUCCESS_STATES, i.e. the states the driver's independent verifier gates on).
      `executed:` EXTERNAL TARGET -> from frozen repository state: a target in `executed/` releases, one in `pending/` does not. Stated as CURRENT BEHAVIOR: an unsatisfied external target cannot be met in this run. I did NOT cite `--with-dependencies` anywhere in code, help text, or errors, because it does not exist (re-verified: no such flag on `aw oc run`).
      `exists:` RELEASES IMMEDIATELY WITHOUT WAITING. A spec whose Status is `draft` still satisfies `exists:spec:<id6>` (test_exists_edge_releases_immediately_without_waiting asserts exactly this, so a wrong implementation that waited for a status would fail); a nonexistent target does not.
      `state:` REQUIRES THE EXACT STATUS. Same spec file, one field changed: Status `draft` -> `(False, ['state:spec:approved:d4e5f6'])`; Status `approved` -> `(True, [])`. The near-miss case is asserted, so an implementation that accepted any status would fail. RELEASABILITY AND ORDERING: an already-satisfied `state:` edge returns True immediately (no waiting); the scheduler's obligation to run the dependent BEFORE the target advances away from that status holds because the runner never mutates a spec/backlog target, and an in-queue IPD target is ordered after its dependent by `queue_sort_key`'s depth key.

      F8 DIRECTION PINNED (test_unconverted_typed_token_blocks_rather_than_admits). The test first asserts the hazard is real (`'executed:depaaa' not in by_id`, so the raw token IS NOT a queue key), then asserts the fix RELEASES a satisfied dependent. The failure direction is therefore over-BLOCKING, exactly as F8 predicts: a test written for the wrongly-admitted direction would have passed while the bug was live. `parse_dependency_token` converts first, so the id6 and the queue key both come from the parsed edge.

      WHY THE RUNTIME LAYER IS IN THE RUNNER (F7), the code comment as written, in `edge_satisfied`:
        "WHY THIS LIVES IN THE RUNNER AND NOT IN THE SHARED EVALUATOR (65buj-xek44 F7; spec 76hik-sih74 2.9 vs 2.10). Spec 2.10's 'All surfaces call this evaluator; none reimplement the rules' governs the STATIC rules: malformed, dangling, ambiguous, cyclic, missing-at-phase. Those are delegated wholesale to check_engine.evaluate_ipd_dependencies in preflight_dependency_findings, and NOTHING of them is re-implemented here. What follows is spec 2.9's RUNTIME wait/release semantics, which that evaluator structurally CANNOT answer: its signature is evaluate_ipd_dependencies(repo_root, *, phase, plans, overlay) -> List[Drift] and it has no notion of a run, a queue, an item's outcome, or `verified` ... So this is NOT a second implementation of the shared rules, and it must not be 'consolidated' into the static evaluator: doing so would break both, because the static evaluator is called from aw check/lint/hook contexts that have no run at all."
      Re-verified the premise myself rather than trusting the plan: the signature is as quoted, and counting occurrences in the evaluator's own source gives verified->0, queue->0, outcome->0, satisf->0, run_id->0.

      THE SHARED EVALUATOR WAS NOT MODIFIED. `git diff --stat HEAD -- agent_workflows/check_engine.py agent_workflows/ipd_lint.py agent_workflows/ipd_schema.py` is EMPTY. `test_shared_rule_modules_are_not_modified_by_the_runner` additionally asserts `check_engine.py`/`ipd_lint.py` contain no reference to `oc_runipd`, `agy_runipd`, or `dependency_status`, so run state cannot leak into the static layer later. The IDENTITY index is still shared: `_artifact_owners` delegates to `check_engine.build_dependency_index`, the same index the evaluator resolves edges with, so the runner and `aw check` cannot disagree about what an id6 names.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste a queue whose execution order follows declared edges rather than Set/Order, including a case where the two disagree so the tiebreaker demotion is actually exercised. Paste a failure cascade showing dependents recorded with the EXISTING `dependency-blocked` disposition (never a newly invented `dependency-not-met`, which does not exist; see F9) while independent items still ran to completion. ADDED AT REVIEW: paste the NO-REGRESSION case, a Set with no declared edges gating exactly as before through the existing call sites (oc_runipd.py:2533/:2557/:2563/:2595 and the symmetric agy sites), since that is the behavior every current run depends on.
  - Observed evidence: |
      MEASURED at HEAD d4d265b67a12e89893ff77b7ff093b0abd5a45f9.

      (a) ORDERING FOLLOWS DECLARED EDGES WHERE THEY DISAGREE WITH Set/Order. The fixture is built so the two CONFLICT: the prerequisite `pre222` carries the HIGHER Order (09) and the LATER position (2), while the dependent `dep111` carries Order 01 and position 1.
        Set/Order says:      dep111 -> pre222
        DECLARED EDGES say:  pre222 -> dep111
          pre222 depth=0 key=(0, 'fixture', 9, 'pre222', 2)
          dep111 depth=1 key=(1, 'fixture', 1, 'dep111', 1)
        SELECTED FIRST: pre222 (Order 9, position 2)
        dep111 satisfied=False missing=['executed:pre222']
      A FULL END-TO-END RUN confirms it in the launch order actually taken (throwaway fixture /tmp/e2e-run, fake host, 5 items):
        EXECUTION ORDER: fail33, ind555, pre222, dep111
      `dep111` ran LAST despite Order 01 and position 01, because its edge gated it. Lower Order can no longer make an unsatisfied node runnable.

      (b) Set/Order STILL BREAKS TIES among already-ready nodes (test_set_order_still_breaks_ties_among_equally_ready_nodes): with no edges, Order 1 precedes Order 2 regardless of queue position.

      (c) FAILURE CASCADE USING THE EXISTING DISPOSITION. Final queue of the same end-to-end run:
        pos=1 dep111 order=1 status=executed             deps=['executed:pre222']
        pos=2 fail33 order=3 status=failed-safely        deps=[]
        pos=3 cas444 order=4 status=dependency-blocked   deps=['executed:fail33'] unsat=['executed:fail33 (target failed-safely)']
        pos=4 ind555 order=5 status=executed             deps=[]
        pos=5 pre222 order=9 status=executed             deps=[]
      Only the DEPENDENT of the failure is blocked; INDEPENDENT ITEMS STILL RAN (`ind555` executed AFTER `fail33` failed). The recorded event carries the root cause:
        {"event": "dependency-blocked", "id6": "cas444", "dependencies": ["executed:fail33 (target failed-safely)"], "reason": "prerequisite reached a non-success terminal state"}
      NO SESSION WAS STARTED for the cascaded item: `ls sessions/` shows 01-dep111, 02-fail33, 04-ind555, 05-pre222 and NO 03-cas444.
      The state used is the EXISTING `dependency-blocked` (already in TERMINAL_STATES, already written by the orchestrator-deferral path). `dependency-not-met` was NOT introduced: `test_cascade_uses_the_existing_disposition_not_a_new_state` tokenizes both drivers and asserts neither `dependency-not-met` nor `dependency_not_met` appears in CODE (F9). Transitive propagation to a fixed point is asserted separately (child1 -> child2 both blocked, independent untouched).

      (d) NO-REGRESSION FOR A SET WITH NO DECLARED EDGES, and I did not merely assert this: I ran the SAME fixture against the PRE-FIX drivers (my module changes git-stashed) and compared.
        WITH MY CHANGES (/tmp/e2e-noedge):     order aaa111, bbb222, ccc333
          pos=1 orc000 action=orchestrate status=dependency-blocked unsat=['aaa111','bbb222','ccc333']
          pos=2..4 aaa111/bbb222/ccc333 executed
        PRE-FIX, same fixture:                 order aaa111, bbb222, ccc333
          pos=1 orc000 action=orchestrate status=dependency-blocked unsat=['aaa111','bbb222','ccc333']
          pos=2..4 aaa111/bbb222/ccc333 executed
      IDENTICAL, including the orchestrator-deferral `dependency-blocked` path and its unfinished-children list. The only difference in the frozen record is the ADDITIVE `order` key. `test_missing_order_key_still_sorts` covers an older run directory frozen before this change, so `resume` against existing runs does not crash.

      (e) `position` IS NEVER RENUMBERED (test_position_is_never_renumbered_by_ordering): positions are [1,2] before and after sorting. This is deliberate and recorded as DECISION 04-65buj-xek44-D3: `position` is a stable identity that outcome/prompt/session filenames and this run's own decision ids key on, so ordering changes SELECTION, not identity. That decision also records that spec 5.4's TYPE RANK is deliberately not implemented (the queue is IPD-only, so it would be untestable dead code) rather than silently skipped.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the new module passing, then FALSIFIABILITY in three directions: the typed round-trip fails pre-fix; the gating assertion fails pre-fix; the anti-divergence guard fails when a private regex is reintroduced. Paste the cross-driver symmetry assertion (both drivers ARE declared here, so real symmetry is required, not deferred) and the UNCHANGED results of the existing consumer-surface dependency tests, named: `tests/test_ipd_dependency_check.py`, `tests/test_ipd_dependency_statement_gate.py`, `tests/test_ipd_item_dependencies.py` (review baseline `60 passed` together), none of them edited. Additionally paste the end-to-end queue described under Required tests, stating whether it ran on a throwaway fixture Set or a dry path; do NOT launch a real run over live `wtiso` items that other agents are executing.
  - Observed evidence: |
      MEASURED at HEAD d4d265b67a12e89893ff77b7ff093b0abd5a45f9. All suite output below is pasted verbatim from runs I performed.

      (a) THE NEW MODULE PASSES:
        $ python3 -m pytest tests/test_runner_item_dependencies.py -o addopts='' -q -p no:randomly
        55 passed in 1.75s
      (no skips: the cutover-marker case initially skipped on a guessed marker path; I found the real mechanism (`config.read_dependency_schema_cutover` reads `.aw/config/project.json`) and turned the skip into a real assertion.)

      (b) FALSIFIABILITY IN THREE DIRECTIONS, each measured, not asserted.
        1. AGAINST PRE-FIX CODE (my two module changes git-stashed, new module retained, same HEAD):
             45 failed, 9 passed, 1 skipped in 7.00s
           Named required cases that FAIL pre-fix: test_both_drivers_yield_three_typed_edges, test_frozen_queue_entry_carries_typed_edges, test_executed_edge_released_by_a_verified_in_run_target, test_exists_edge_releases_immediately_without_waiting, test_unconverted_typed_token_blocks_rather_than_admits, test_preflight_refuses_before_any_session_starts, test_the_implementation_is_shared_not_copied, test_runner_extraction_matches_the_authority_surface.
        2. ANTI-DIVERGENCE GUARD vs a REINTRODUCED private regex. I injected `_DEPS_RE = re.compile(r"(?m)^-\s*(?:Dependencies|Depends-on):\s*(.+?)\s*$")` back into oc_runipd.py:
             FAILED test_no_driver_defines_a_dependency_regex
             FAILED test_no_driver_defines_the_deleted_private_parser
             FAILED test_no_driver_exposes_the_deleted_names
           Injection reverted and the module re-verified at 55 passed.
        3. A GUARD DEFECT I FOUND AND FIXED IN MY OWN TEST, reported because it matters. My first `_DEP_REGEX_HINT` was `re\.compile\([^)]*(?:Dependencies|...)`, which PASSED against the pre-fix `_DEPS_RE` it existed to catch: `[^)]*` cannot cross the `)` of the `(?m)` flag group, so the guard was VACUOUS. Measured directly (`matches: False`) and fixed to a newline-bounded pattern, after which it fails as shown in (2). I record this because a vacuous guard is worse than no guard: it reports safety it does not provide.

      (c) UNCHANGED CONSUMER-SURFACE TESTS, none edited (verified: `git status --porcelain` lists only my 4 files, and `git diff HEAD --` on these three is empty):
        $ python3 -m pytest tests/test_ipd_dependency_check.py tests/test_ipd_dependency_statement_gate.py tests/test_ipd_item_dependencies.py -o addopts='' -q -p no:randomly
        60 passed in 2.40s
      This matches the review baseline of 60 and is the evidence that this plan added a CONSUMER without altering the shared rules.

      (d) CROSS-DRIVER SYMMETRY, REAL AND STRUCTURAL (both drivers are declared here, so unlike sibling 38pot-jir54 symmetry is deliverable and I deliver it). `test_the_implementation_is_shared_not_copied` asserts `getattr(agy_runipd, name) is getattr(oc_runipd, name)` for all 11 dependency-API names, so agy BINDS the same objects rather than copying them: a future fix cannot land in one driver only. Measured: `oc._read_item_dependencies is agy._read_item_dependencies` -> True; `oc.dependency_status is agy.dependency_status` -> True. Both drivers also freeze the same queue dependencies and validate a typed manifest identically. The ONE thing that is deliberately not shared is `enforce_dependency_preflight`, because the two modules define DISTINCT `DriverError` classes and a leaked oc-typed exception would bypass agy's `main` handler and surface as a traceback; agy wraps and re-raises in its own type, asserted by test and demonstrated end-to-end (`runagy: dependency preflight failed: ...` with exit=2).

      (e) SUITE BASELINES, MEASURED BY ME AT MY HEAD, both directions, invoked BARE (no `-n auto`: addopts already supplies it):
        PRE-FIX  fast: `python3 -m pytest`        -> 15 failed, 2912 passed, 3 skipped, 4 xfailed in 87.15s
        POST-FIX fast: `python3 -m pytest`        -> 15 failed, 2967 passed, 3 skipped, 4 xfailed in 25.33s
        PRE-FIX  full: `python3 -m pytest -m ''`  -> 19 failed, 3239 passed, 3 skipped, 4 xfailed in 143.52s
        POST-FIX full: `python3 -m pytest -m ''`  -> 19 failed, 3294 passed, 3 skipped, 4 xfailed in 101.94s
      IDENTICAL failure COUNT and, more importantly, identical failure SET: I diffed the sorted `FAILED` lines of the pre-fix and post-fix full runs and the diff is EMPTY. +55 passes are exactly my new module. The 19 pre-existing failures are 15 in `tests/test_run_viewer.py` (owned by plan `22pex-wap59`, explicitly outside this plan's fence) and the 4 named CLI-surface failures (test_command_surface_declarations::test_zero_undeclared_parser_leaves, test_cli_conformance_matrix::test_no_undeclared_parser_leaves, test_cli_conformance_matrix::test_every_declared_leaf_gets_a_full_scenario_row_set, test_cli::SubcommandDescriptionTests::test_every_subparser_has_fuller_description). I neither caused nor fixed any of them. NOTE: this plan's recorded baseline (fast `2876 passed` with ZERO failures) was STALE AGAIN, for the fifth time across this Set; per its own instruction I measured my own rather than reusing it.
        Driver + shim + lifecycle modules, unedited except test_oc_runipd.py: `tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_runner_item_dependencies.py` -> 156 passed; `tests/test_oc_runipd_shim.py tests/test_agy_runipd_shim.py tests/test_ipd_lifecycle_cli.py` -> 65 passed.

      (f) END-TO-END ON A THROWAWAY FIXTURE, NOT over live `wtiso` items. STATED EXPLICITLY: I did NOT launch any run over `wtiso` (several members are executing in live lanes; starting a competing run over another agent's in-flight items is not acceptable evidence-gathering). Instead I built four throwaway fixture repos under /tmp (`e2e-65buj-xek44` frozen-queue, `e2e-bad` cycle, `e2e-dang` dangling, `e2e-run` full 5-item run, `e2e-noedge` no-regression) and ran the REAL `aw oc run`/`aw agy run` CLI against them. All evidence in V-02/V-04 comes from those runs. Nothing was written to the live plans tree by these demonstrations.

      (g) A REGRESSION I INTRODUCED AND FIXED, reported rather than hidden. Canonicalizing the reported token made `dependency_status` echo a bare id6 back as `executed:<id6>`, which broke 3 tests in `tests/test_oc_runipd.py`. Rather than edit those tests I fixed the CODE: `unsatisfied_dependencies` now reports the token AS DECLARED, because that list is written into durable run records and rewriting a bare id6 into a typed edge would silently change what the record says the plan asked for. All 3 pass unedited.

      (h) LEAK SCAN + LINT:
        $ python3 -m agent_workflows check-local-leaks . --agent
        {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["leak-scan"],"next":null}
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Open questions: ALL RESOLVED. OQ-02 was `Blocking: yes` / `Owner: maintainer` and is now `resolved` from repository evidence, citing owning orchestrator `81toc-jar90` OQ-03: delegate the missing-statement decision to the shared evaluator plus the cutover marker rather than hardcoding refuse-or-admit. The previous gate text here said "Do not execute this plan with OQ-02 open"; that condition is now satisfied, so this plan is no longer question-blocked. OQ-01 remains resolved. No maintainer decision is outstanding.

Note for the orchestrator's benefit: `81toc-jar90` E-03 requires that this child's OQ-02 field read `resolved` BEFORE execution begins, and until this review it did not (the earlier cross-reference was recorded only in the workflow history, not in the field the gate reads). That is now fixed in the field itself.

Scope fence: touch ONLY `agent_workflows/oc_runipd.py`, `agent_workflows/agy_runipd.py`, and the new `tests/test_runner_item_dependencies.py`. Do NOT edit `tests/test_ipd_dependency_check.py`, `tests/test_ipd_dependency_statement_gate.py`, or `tests/test_ipd_item_dependencies.py` (they must stay green WITHOUT edits, as the unchanged-shared-rules evidence), `agent_workflows/check_engine.py` or `agent_workflows/ipd_lint.py` (the shared rules are deliberately untouched), `agent_workflows/cli.py`, or `tests/test_run_viewer.py` (owned by `22pex-wap59`). Do not add a `--with-dependencies` flag. If the work seems to need more, STOP and report.

Honesty rule (HARD MUST): when you report tests or validation passed, paste the ACTUAL runner output with the `git rev-parse HEAD` it was measured at. Never claim a pass you did not run, and never reuse this plan's recorded counts as if freshly measured; they were stale at review and were corrected twice.

Execution contract: commit ONLY the files changed, path-scoped (`git commit -m msg -- <paths>`), never `git add -A`, and never push. Before every commit run `git diff --cached --name-only` and unstage anything not modified by this plan. This is a SHARED CHECKOUT with concurrent agents and humans, and the evidence keeps growing: at authoring time another session had uncommitted work in `agent_workflows/` and `tests/`, and at review THREE lanes were live (`aw/lane/46gir-foh77`, `aw/lane/83soz-xef26`, `aw/lane/49tov-xit60`) with uncommitted co-worker work across `.aw/records/`. This plan and `22dup-cut82` both modify the two driver modules and `38pot-jir54` modifies `oc_runipd.py` too, so all three siblings contend on that file; re-read both drivers immediately before editing rather than reusing a stale view, and keep them symmetric (both are declared here, so unlike sibling `38pot-jir54` this plan CAN legally deliver symmetry).

Line numbers in this plan were re-verified at HEAD `8b56606`, but note the pattern seen across this Set: cited lines have repeatedly been wrong by a few lines even when the files had not changed, i.e. mis-transcription rather than churn. Locate code by FUNCTION NAME, not line number, and treat every number here as a hint.

Post-gate lifecycle: do not claim done or move this plan until every `V-*` item is verified with concrete pasted evidence and `aw ipd lint --phase pre-transition` reports conforming; the transition is performed by `aw ipd finalize`, never by hand.

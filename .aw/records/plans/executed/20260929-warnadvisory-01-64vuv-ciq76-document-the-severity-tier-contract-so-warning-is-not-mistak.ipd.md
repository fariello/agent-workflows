---
id: 64vuv-ciq76
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/64vuv-ciq76.jsonl; use `aw show 64vuv-ciq76`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Document the severity tier contract so warning is not mistaken for advisory, and pin the six consumers that enforce it

## Concern

The check engine's severity vocabulary (`error` / `warning` / `info`) reads as a three-level scale of seriousness, but for the exit-code contract it is a TWO-level one: `artifact_core.drift_exit_code` is `1 if any(getattr(d, "severity", "") != "info" for d in drift) else 0`, so `info` is the ONLY tier that does not fail a gate. Measured at base by driving the function directly: `error` -> 1, `warning` -> 1, `warn` -> 1, `info` -> 0, `""` (empty) -> 1, `"advisory"` -> 1, `"INFO"` -> 1, `[]` -> 0. A rule author who wants "report it but do not fail the tree" reaches for the tier NAMED `warning` and gets a failing gate. This has been reasoned through wrongly repeatedly and caught only at review: backlog `10jag-qey94` cites `66vip-yit47` E-05 (authored "register at warning so the repository does not fail its own check for documenting itself", which defeats its own stated goal; review corrected it to `info`), and authoring found two MORE independent instances the item does not mention, `54vor-paz95` (whose `check.ipd-lint-diagnostic` was authored "advisory" and spelled `warning`, corrected to `info` at review, recorded as DECISION 02-54vor-paz95-D1) and `21xoz-nij91` (whose E-01 expected "aw check plans exits 0" from a `warn` tier, review PR-001 measuring it unachievable). The contract is defended today ONLY by prose comments inside `check_engine.py`, which is where authors already are when they get it wrong: 9 such comments in that one file, and 32 `drift_exit_code` references across the package. NOTHING in `docs/` states the contract at all, and NO test asserts that the tier vocabulary means what the comments say.

## Scope

IN: (a) publish the contract ONCE in `docs/cli-output-contract.md` beside the exit-code semantics it governs, naming `info` as the only non-failing tier, the fail-closed treatment of an empty or unrecognized severity, and the SECOND contract (`aw commit` / `aw work begin` / `aw ipd lint`, where `warning` is genuinely non-blocking) so a reader learns both rather than half; (b) a new behavior test module pinning the `drift_exit_code` severity mapping including the fail-closed cases, the registry's conformance to the three-value enum, and the existence of at least one `info` rule, so the contract is enforced by execution rather than by comment; (c) one CHANGELOG line. OUT, and this is the load-bearing exclusion: CHANGING what any tier MEANS, i.e. backlog `10jag-qey94`'s options (b) "add a fourth advisory tier" and (c) "make warning non-failing and promote today's warning rules to error". Those re-tier 12 live `warning` rules and change CI behavior tree-wide, and the item itself files them for a MAINTAINER DECISION; OQ-01 puts the question to the maintainer rather than this plan answering it. Also OUT: any edit to `artifact_core.drift_exit_code` or to any `RuleSpec` severity (no behavior changes at all; this plan is documentation plus tests); the `aw check` errors/warnings TALLY, which is a separate measured defect owned by pending plan `76sax-xum72` (set `checkinfotally`) and backlog `51cot-zef59`; the volume of the rendered findings report (backlog `79quf-hiz26`); and deleting or consolidating the 9 existing `check_engine.py` comments, since a reader at the registry still benefits from a local statement (E-02 adds a pointer instead).

## Goal

Make the severity tier contract LEARNABLE from documentation and ENFORCED by a test, so the next rule author does not have to rediscover it at review. After this plan, `docs/cli-output-contract.md` states which tiers fail a gate and which do not, states that `aw commit` / `aw work begin` / `aw ipd lint` apply a DIFFERENT and narrower rule, and a test module fails if either contract silently changes. No tier changes meaning; whether one should is put to the maintainer as an open question with the re-tiering cost measured.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces.

### Task group 1: Confirm both contracts at the execution base before writing a word about them

- [x] E-01 RE-MEASURE BOTH CONTRACTS, because this plan's entire deliverable is a statement ABOUT behavior and a stale statement is worse than none. (1) Drive `artifact_core.drift_exit_code` with a one-element drift list for each of `error`, `warning`, `warn`, `info`, `""`, `"advisory"`, `"INFO"`, and with `[]`, and paste the eight results. (2) Print the registry severity census: `python3 -c "from agent_workflows import check_engine as ce; from collections import Counter; print(len(ce.RULE_REGISTRY), Counter(s.severity for s in ce.RULE_REGISTRY.values()))"`, and print `ce._DEFAULT_RULESPEC`. (3) Enumerate EVERY consumer that branches on a severity being `info`, with `git grep -n 'severity.*"info"' -- agent_workflows/ | grep -E 'if |!=|=='` filtered of `severity="info"` constructions and `severity_label` calls, and classify each hit by WHICH PREDICATE SHAPE it applies: `non-info-fails` (the exit-code shape) or `warning-is-advisory` (the commit-gate shape). At authoring, and re-confirmed at review, there are exactly seven such sites in six files (F-06). THREE PREDICATE SHAPES ALREADY EXIST, NOT TWO, so do not expect a two-way split: six of the seven sites use `non-info-fails`, and only `work_cmd._validate_plan_via_engine` uses `warning-is-advisory`. `ipd_lint`'s carrier merge sits at a lifecycle gate but applies the `non-info-fails` shape, which is exactly why E-02 must state the gates individually (F-10). ALSO RECORD, per site, whether it branches on anything BESIDES severity: `work_cmd._validate_plan_via_engine` additionally routes `check_engine._SCOPE_DRIFT_RULE` to advisory by RULE ID despite its registered `error`, and a document that omits that override is incomplete about that gate. STOP AND REPORT only if a site applies neither predicate shape, or if `drift_exit_code` no longer exempts `info` alone: the document E-02 writes would then be describing behavior that no longer exists, and the correct response is to re-scope rather than publish a false statement. Finding a THIRD shape is NOT a stop condition, because the third shape is already present at base and E-02 is written to describe it.
  - Depends on: none
  - Expected outcome: the eight exit codes pasted, showing `info` and `[]` alone yielding 0; the registry census and the `error` default printed; and every severity-branching consumer enumerated with its predicate shape named and any non-severity branch recorded beside it, with the count stated. Re-derive every number here; do NOT restate the registry census or the site count written in this plan's Findings, which were measured at authoring and have already drifted once (F-11). This is the evidence base E-02 and E-03 write from, so nothing downstream restates a number this item did not produce.
  - Execution state: performed

### Task group 2: Publish the contract where a reader will find it

- [x] E-02 In `docs/cli-output-contract.md`, add a subsection under `## 3. Exit Code Semantics` (which already states the `0`/`1`/`2` classification and is the section this contract refines) stating the severity tier contract, using ONLY figures E-01 produced. It must state: that `Diagnostic` severity is `error` / `warning` / `info` as section 2 already lists; that for the `--check` / findings exit code, `info` is the ONLY tier that does not contribute to exit 1, so a `warning` fails a gate exactly as an `error` does; that an ABSENT, EMPTY, or unrecognized severity is treated as FAILING (fail closed), and that an unregistered rule id is stamped `error` by `check_engine._DEFAULT_RULESPEC`, so forgetting to register a rule yields the STRICTEST behavior rather than the laxest; and that the authority is `artifact_core.drift_exit_code` and `check_engine.RULE_REGISTRY`, cited by symbol. Then state the SECOND contract explicitly and in the same place, and state it PER GATE rather than as one rule covering both, because the two gates do NOT agree and a document claiming they do would be false (F-10). At `aw commit` and `aw work begin` (`work_cmd._validate_plan_via_engine`), `error` refuses, `warning` prints as a non-blocking advisory, and `info` is dropped silently. At `aw ipd lint`'s durable-carrier merge, only `info` is advisory and a `warning` BLOCKS, which is the exit-code rule rather than the commit-gate one. So the honest summary is that `info` is advisory EVERYWHERE, while `warning` is advisory at exactly two gates and failing everywhere else. Name the practical consequence a rule author needs: to add a rule that reports without ever failing anything, register `info`. ALSO STATE THE ONE RULE-ID OVERRIDE, because a reader who trusts the severity table alone will be wrong about it: `work_cmd._validate_plan_via_engine` routes `check.scope-drift` to the advisory list BY RULE ID even though it is registered `error`, deliberately (its in-code comment records that lowering its registered severity would affect `aw check`, CI and the pre-commit hook), so severity is not the only input at that gate. Write it as USER-FACING prose with no em or en dashes (AGENTS.md). Do NOT restate the per-rule reasoning that belongs in `check_engine.py`, and do NOT edit any `.py` file in this item.
  - Depends on: E-01
  - Expected outcome: `git diff docs/cli-output-contract.md` shows one new subsection under section 3 stating the exit-code contract and the gate contracts PER GATE (not merged), every claim traceable to an E-01 measurement, and citing `artifact_core.drift_exit_code`, `check_engine.RULE_REGISTRY`, `check_engine._DEFAULT_RULESPEC`, `work_cmd._validate_plan_via_engine` and `check_engine._SCOPE_DRIFT_RULE` by symbol. The subsection must NOT contain a sentence asserting that `warning` is non-blocking at `aw ipd lint`, which is false (F-10). No other file touched by this item.
  - Execution state: performed

- [x] E-03 ADD THE POINTER AT THE PLACE AUTHORS ALREADY STAND, so the new document is reachable from the code rather than needing to be known about. In `agent_workflows/check_engine.py`, at the `RULE_REGISTRY` definition's leading comment block (the one beginning "The versioned rule registry: stable rule id -> RuleSpec"), add ONE sentence naming `docs/cli-output-contract.md` section 3 as the published contract for what each severity does to an exit code. This is COMMENT-ONLY and changes no behavior. Do NOT delete, shorten, or consolidate any of the 9 existing comments in this file that re-derive the contract locally (F-07): each sits beside the specific rule whose severity it justifies and is load-bearing for that rule's review history. THIS ITEM PUTS `agent_workflows/check_engine.py` INTO `- Scope-Paths:`. DO THE EDIT: it is one comment sentence, it costs nothing, and the whole finding this plan exists to close (F-02, three authors wrong at the registry) is that the registry is where authors stand when they get it wrong, so a pointer there is the single highest-value line in the plan. The SKIP branch exists only for a genuinely blocking condition (for example the comment block has been restructured such that no single sentence fits), and taking it REQUIRES recording the specific reason in the execution state, not a preference. If skipped, the declared path goes unused, which `aw ipd finalize` satisfies with a `--scope-ack` for the declared-but-unmodified path rather than needing a `--scope-reason`.
  - Depends on: E-02
  - Expected outcome: either `git diff agent_workflows/check_engine.py` shows exactly one added comment sentence naming the doc section and no code change, or the item is recorded SKIPPED with a reason and the file is untouched.
  - Execution state: performed

### Task group 3: Make the contract fail loudly if it changes

- [x] E-04 Add `tests/test_severity_tier_contract.py`, a BEHAVIOR test pinning the contract so a future change to it is deliberate and visible rather than silent. It must cover: (1) THE EXIT MAPPING, that `artifact_core.drift_exit_code` returns 0 for a lone `info` finding and for an empty list, and 1 for `error`, for `warning`, and for an unrecognized severity string, which is the exact property the documentation asserts; (2) FAIL-CLOSED ON ABSENCE, that a legacy three-positional `Drift(location, rule, detail)` carrying no severity yields 1, since that is what keeps every pre-enrichment producer blocking; (3) REGISTRY ENUM CONFORMANCE, that every `RuleSpec.severity` in `check_engine.RULE_REGISTRY` is one of the three values, which is UNPINNED today (F-08) and is what makes a typo such as `warn` or `advisory` silently fail closed instead of being caught; (4) THE CONSERVATIVE DEFAULT, that `check_engine.rule_spec` on a rule id that is not registered returns severity `error`; (5) AT LEAST ONE ADVISORY RULE EXISTS, that some registered rule carries `info`, so the advisory tier cannot be emptied without a test failing and a human noticing. Assert this as a NON-EMPTY property (`>= 1`), never as the measured count, which was 7 at authoring and 11 at review (F-11). Do NOT assert an exact COUNT of rules or an exact per-severity distribution: the registry grows by design and such an assertion would fail on every unrelated rule addition, which is churn rather than protection. Do NOT read `artifact_core.py` or `check_engine.py` source with `inspect`, `ast`, regex, or substring search, do NOT assert on symbol censuses or caller counts, and do NOT assert that any comment text is present (AGENTS.md "TEST OUTCOMES, NOT CODE STRUCTURE"; GUIDING_PRINCIPLES P16). Every assertion calls the real function and checks its real return value.
  - Depends on: E-01
  - Expected outcome: a new test module that passes at the base (it pins existing behavior, so it must go green immediately) and that FAILS if `drift_exit_code`'s predicate is inverted, if a registry entry acquires an out-of-enum severity, if `_DEFAULT_RULESPEC` is loosened below `error`, or if the last `info` rule is removed.
  - Execution state: performed

### Task group 4: Verify and close out

- [x] E-05 Verify the whole change and record it. Confirm the new documentation contains no em or en dash: `git diff docs/cli-output-contract.md | grep -nP '[\x{2013}\x{2014}]'` must print nothing. Run the suite BARE as `python3 -m pytest` and paste the actual summary line. Run `python3 -m agent_workflows check all` and report its exit code, noting whether any finding is error-or-warning versus `info` rather than claiming a finding count (the tree is LIVE and its counts move; see F-09). The same re-derive rule covers EVERY live figure and not only the findings count (F-11): if this item reports a registry census, a reference count, or a test-module count, it must re-derive it and must not compare against any number in this plan's Findings, three of which moved between authoring and review. Note specifically that the live tree measured ZERO `warning` findings at review, so an error-or-warning-versus-`info` breakdown with an empty warning tier is a correct observation and not a defect. Run `aw sanitize --agent; echo rc=$?`. Add ONE `CHANGELOG.md` line describing the published contract and the new test, in the existing entry style, with no em or en dashes.
  - Depends on: E-02, E-03, E-04
  - Expected outcome: no en/em dash in the new prose; suite green with the summary pasted; `aw check all` exit code reported with the error-or-warning versus `info` breakdown stated; sanitizer rc 0; one CHANGELOG line added.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Cite code by SYMBOL or by a quoted content string; the line offsets in the Findings table are at authoring and are approximate by execution time (spec `ipd-structure-and-linting` Section 10.2; advisory `IPD-C801`).
- Severity has ONE authority, `check_engine.RULE_REGISTRY` read through `check_engine.rule_spec` and stamped onto a `Drift` by `check_engine.enrich_drift`. An unregistered rule id falls back to `_DEFAULT_RULESPEC`, measured `RuleSpec(severity='error', assurance='repository', determinism='deterministic', invariant='')`, so the failure direction for an unclassified rule is deliberately strict.
- There are TWO PREDICATE SHAPES across THREE consumer groups, and conflating them is the mistake this plan must not repeat. The `non-info-fails` shape exempts only `info` and is used by `artifact_core.drift_exit_code`, by `runner_shared` at three sites, by `artifact_adopt`, AND by `ipd_lint`'s carrier merge. The `warning-is-advisory` shape is used at exactly ONE site, `work_cmd._validate_plan_via_engine` (`aw commit` and `aw work begin`), where it also routes `check_engine._SCOPE_DRIFT_RULE` to advisory by RULE ID despite its registered `error`. So `ipd_lint` is a LIFECYCLE GATE that applies the EXIT-CODE shape, which is why "the lifecycle gates treat `warning` as advisory" is false as a general statement (F-10). `work_cmd._validate_plan_via_engine`'s docstring states the distinction verbatim under the heading "NOTE ON STAGED SEVERITY AND THE TWO-CONTRACTS DISTINCTION (IPD 73qiz-wuy53)", and its own partition loop is the authority for the rule-id override.
- `warning` is also used as a STAGING tier en route to `error`: executed plan `17mox-xoc89` records that `check.ipd-priority-required` and `check.ipd-work-kind-required` end at `error` once the pending corpus is free of sentinels. So `warning` is not a permanent exemption anywhere, which is a further reason not to redefine it casually.
- User-facing prose (which `docs/` and `CHANGELOG.md` are) must contain no em or en dashes; internal artifacts such as this plan are exempt (AGENTS.md).
- Tests must exercise behavior and assert on real outputs; a test that reads production source text or counts symbols is forbidden (AGENTS.md "TEST OUTCOMES, NOT CODE STRUCTURE"; GUIDING_PRINCIPLES P16). This is why E-04 calls the functions rather than grepping them.
- Run the suite BARE as `python3 -m pytest`; do not add `-n0`, a second `-q`, or `-p no:randomly` (AGENTS.md "HOW TO RUN THE SUITE").
- Commit through `aw commit 64vuv-ciq76 -- <paths>`; never `git add -A`, never `-a`, never push.

## Findings

| # | Location (at authoring) | Finding |
| --- | --- | --- |
| F-01 | `artifact_core.drift_exit_code`, "return 1 if any(getattr(d, "severity", "") != "info" for d in drift) else 0" (~:689) | THE ITEM'S MEASUREMENT REPRODUCES EXACTLY, AND EXTENDS. Driven directly at authoring: `error` -> 1, `warning` -> 1, `info` -> 0, `""` -> 1, matching backlog `10jag-qey94` verbatim. Also driven, and NOT in the item: `warn` -> 1, `"advisory"` -> 1, `"INFO"` -> 1 (so the test is case-sensitive and exact-match, and no near-miss spelling is advisory), and `[]` -> 0. The docstring already states the intent ("an `info`-severity finding is ADVISORY ... only error/warning-class findings drive the nonzero exit. A legacy 3-field `Drift` carries an empty `severity` and is therefore still treated as failing"), so the CODE and its DOCSTRING agree and the defect is purely that neither is published where an author looks. |
| F-02 | `.aw/records/reviews/`, three separate review records | THE TRAP HAS THREE RECORDED INSTANCES, NOT THE ONE THE ITEM CITES, which strengthens the case for documenting it and is the single most useful thing authoring added. (1) `66vip-yit47` PR-201, the instance the item names: E-05 authored "WARN rather than error, or the repository would fail its own check for documenting itself", corrected to `info`. (2) `54vor-paz95` PR-902, which the item does NOT mention: its `check.ipd-lint-diagnostic` was authored as "advisory" and spelled `warning`; the `check_engine.py` registry comment records the correction as DECISION 02-54vor-paz95-D1, "`info`, AND THAT IS A MEASUREMENT, NOT THE PLAN'S LITERAL WORD". (3) `21xoz-nij91` PR-001, also not mentioned: "E-01's `warn`/`warning` TIER STILL EXITS 1, so 'aw check plans exits 0 on a finished carrier' was unachievable as written", and its D-1 row records that the reviewer had to check rather than accept the authored word. Three independent authors, three reviews, same error. Each was caught only BECAUSE a reviewer measured; nothing structural stopped it. |
| F-03 | executed plan `73qiz-wuy53` (`gatesev` Order 01), finalized 2026-09-25; `work_cmd._validate_plan_via_engine` | THE ITEM'S PREMISE HAS MOVED SINCE IT WAS FILED, AND ITS OPTION (a) IS NOW PARTLY WRONG AS WRITTEN. The item was filed 2026-09-21 asserting flatly that "only `info` is genuinely advisory". On 2026-09-25, FOUR DAYS LATER, `73qiz-wuy53` executed and changed `aw commit` and `aw work begin` to partition findings so that `warning` prints as a non-blocking advisory and only `error`-class findings refuse. So `warning` IS genuinely advisory at those two gates, and at `ipd_lint`'s carrier merge, while remaining failing for the exit code. CONSEQUENCE, and it is why this plan is documentation and not a rename: the item's option (a) says to "rename the tier in the docs so the vocabulary stops implying a scale it does not have", but the vocabulary now DOES carry a real three-level distinction, just not a uniform one. A blanket rename would destroy a distinction `73qiz-wuy53` deliberately created. The correct fix is to publish BOTH contracts, which is what E-02 does. |
| F-04 | `docs/`, `CONTRIBUTING.md`, `GUIDING_PRINCIPLES.md`, `README.md` | THE CONTRACT IS PUBLISHED NOWHERE, WHICH IS THE ACTUAL ROOT CAUSE. `git grep -l drift_exit_code` over `docs/` and the root docs returns `docs/cli-output-contract.md` and `CHANGELOG.md` only, and the single `cli-output-contract.md` hit is section 10's remark that "the `0`/`1`/`2` exit classification of `drift_exit_code` carries over unchanged", which says nothing about severity. Section 2 lists `Diagnostic.severity` as "(`error`, `warning`, `info`)" with no statement of what each DOES, and section 3 states the `0`/`1`/`2` exit classification without mentioning severity at all. The one severity-vs-gate statement anywhere in user-facing prose is `CONTRIBUTING.md`'s incidental note that a missing plans manifest "is reported at `info` severity, not as a failure" (a single rule's behavior, not the contract). `GUIDING_PRINCIPLES.md` discusses severity only as a RENDERING convention (`[ERROR]` / `[WARN ]` / `[INFO ]` labels). So an author's only route to the contract is reading `check_engine.py` comments, and F-02 shows three authors who had read that file and still got it wrong. |
| F-05 | `tests/`, `git grep -l drift_exit_code -- tests/`; `tests/test_work_gate_severity.py` | NO TEST ASSERTS THE EXIT-CODE CONTRACT AS A CONTRACT, THOUGH THE COMMIT-GATE CONTRACT IS ALREADY WELL PINNED. CORRECTED AT REVIEW, twice. (1) The module count is NINE, not seven (`test_check_engine`, `test_check_engine_from_spec_missing`, `test_check_engine_release_gate`, `test_check_engine_spec_criteria`, `test_plans_index`, `test_prompts_index`, `test_research_index`, `test_runner_shared`, `test_work_gate_severity`). (2) More materially, the claim "no test asserts the contract" is FALSE OF THE COMMIT GATE: `tests/test_work_gate_severity.py` pins that contract thoroughly in eleven passing tests, including `test_commit_warning_drift_commits_with_advisory`, `test_commit_error_drift_refuses_without_committing`, `test_commit_unregistered_rule_refuses_fail_closed`, `test_commit_mixed_warning_and_error_refuses_and_names_both`, `test_commit_scope_drift_commits_with_advisory`, `test_scope_drift_registered_severity_is_error`, and the three `work_begin` twins. So the GAP E-04 fills is specifically the EXIT-CODE half: nothing pins the empty-severity fail-closed case, the unrecognized-string case, the `_DEFAULT_RULESPEC` fallback, registry enum conformance, or the existence of an `info` rule. The two incidental assertions the plan names are real and do cover `info` -> 0 and `warning` -> 1 per rule (`test_drift_exit_code_info_versus_warning`; `test_the_warn_tier_does_not_fail_the_gate_but_the_error_tier_does`, whose NAME is itself a small instance of the confusion while its inline comment is correct). | `git grep -l drift_exit_code -- tests/` -> nine paths. `python3 -m pytest tests/test_work_gate_severity.py -o addopts=""` -> `11 passed in 1.18s`, with the method names listed above read from the file. |
| F-06 | `git grep -n 'severity.*"info"' -- agent_workflows/`, filtered to branching sites | SEVEN CONSUMERS IN SIX FILES BRANCH ON THE `info` TIER, and they split cleanly across the two contracts, which is what makes a two-contract document honest rather than hand-waving. EXIT-CODE contract (non-`info` is failing): `artifact_core.drift_exit_code`; `runner_shared` at three sites (the run-start attention validity report, and two RUN-STRUCTURE-PREFLIGHT loops over `specs.validate_spec` and `backlog.validate_item`); `artifact_adopt`'s post-adopt diagnostic print. LIFECYCLE-GATE contract (`warning` is advisory): `work_cmd._validate_plan_via_engine`; `ipd_lint`'s `(advisory if d.severity == "info" else blocking)` carrier merge. Note `ipd_lint` sits in the gate class but uses the OLDER predicate shape (`info` advisory, `warning` blocking), so it is a THIRD behavior in practice. E-01 re-derives this set at execution and E-02 must not overclaim uniformity within the gate class. |
| F-07 | `agent_workflows/check_engine.py` | THE COMMENT LOAD IS THE SYMPTOM, AND MEASURING IT JUSTIFIES THE FIX'S SHAPE. Nine comments in this ONE file exist to restate that `warning` fails the gate, several in shouting caps ("DO NOT READ `warning` AS 'cannot fail anything' (measured, not assumed)" appears twice, at the `check.review-decision-unescalated` and `check.identity-absent-from-name` entries). Package-wide there are 54 `drift_exit_code` references at review, against the 32 authoring recorded, so that figure has ALREADY DRIFTED by 22 in the days between authoring and review and must be re-derived rather than quoted (F-11). The item names four rules whose comments discuss it; authoring verified all four and review re-verified every one unchanged: `check.stale-index-missing` `info`, `check.system-layout-missing` `warning`, `check.identity-absent-from-name` `warning`, `check.live-bug-ungated` `error`, so the four span three tiers and the comments are genuinely about the contract rather than about one tier. These comments must NOT be deleted in favor of the new document (E-03 forbids it): each records a specific rule's review history and a reader at the registry needs it locally. The document ADDS a reachable statement; it does not replace nine local ones. |
| F-08 | `check_engine.RULE_REGISTRY`, driven | THE ENUM IS CONFORMANT TODAY AND UNPROTECTED, so the trap has a silent sibling worth closing cheaply. Measured at authoring: 52 rules, 33 `error`, 12 `warning`, 7 `info`, ZERO out-of-enum. RE-MEASURED AT REVIEW: 56 rules, 33 `error`, 12 `warning`, 11 `info`, still ZERO out-of-enum, so the registry grew by four `info` rules in days and every count here is context rather than a bar (F-11). What is STABLE and is what E-04 actually pins: zero out-of-enum severities, at least one `info` rule, and 12 `warning` rules (unchanged, and the figure OQ-01 rests on). But nothing asserts that, and `drift_exit_code` matches `info` EXACTLY, so a typo (`warn`, `Info`, `advisory`) would register cleanly, pass every existing test, and silently fail the gate on a rule its author intended as advisory. That is the same defect class as the item's, reached by a different route, and E-04 item (3) closes it with one assertion. Deliberately NOT asserting the counts: the registry grows by design. |
| F-09 | live tree, `check_types` per type at authoring | NO VALIDATION MAY ASSERT A FINDING COUNT. Measured across the nine record types at authoring: 25 findings total, 15 `error`, 1 `warning`, 9 `info`, `drift_exit_code` 1. The `error` bulk is 11 `check.ipd-uncarried-obligation` plus 2 `check.lifecycle-transition-invalid` plus 2 `check.name-nonconformant`, and 8 of the 9 `info` are `check.collisions-not-checked` (one per type, a design notice rather than a defect). These numbers move with the live artifact tree and with other agents' in-flight work, exactly as `76sax-xum72` F-02 and backlog `79quf-hiz26` measured for `check.scope-drift`. So E-05 reports an exit code and a severity BREAKDOWN, never a count compared against a number written here. |
| F-10 | `work_cmd._validate_plan_via_engine`; `ipd_lint` carrier merge, "(advisory if d.severity == \"info\" else blocking)"; `check_engine._SCOPE_DRIFT_RULE` | **E-02 AS AUTHORED WOULD HAVE PUBLISHED A FALSE STATEMENT, WHICH IS THE ONE OUTCOME A DOCUMENTATION PLAN MUST NOT PRODUCE.** E-02 instructed the executor to write that "at the lifecycle gates (`aw commit` and `aw work begin` ..., and `aw ipd lint`'s carrier merge), `error` refuses, `warning` prints as a non-blocking advisory, and `info` is silent". The `ipd_lint` half is WRONG: its merge is `(advisory if d.severity == "info" else blocking)`, so a `warning` there is BLOCKING, which is the exit-code shape and not the commit-gate shape. The plan's own F-06 says this correctly ("`ipd_lint` sits in the gate class but uses the OLDER predicate shape ... so it is a THIRD behavior in practice") and even warns "E-02 must not overclaim uniformity within the gate class", so the plan CONTRADICTS ITSELF between a finding and the item that consumes it, and the item is what an executor follows. A SECOND omission compounds it: at the commit gate, severity is not the only input, because `check.scope-drift` is routed to advisory BY RULE ID despite being registered `error` (verified: `rule_spec('check.scope-drift').severity == 'error'`, and `test_work_gate_severity.test_commit_scope_drift_commits_with_advisory` plus `test_scope_drift_registered_severity_is_error` both pass), so a reader applying the severity table alone gets that rule wrong. E-02 and V-02 now require both, stated per gate. | Read `work_cmd._validate_plan_via_engine`'s partition loop (`if enriched.rule == _ce._SCOPE_DRIFT_RULE: advisory` before the `elif enriched.severity == "warning"` branch) and `ipd_lint`'s one-line merge. `ce.rule_spec('check.scope-drift')` -> `RuleSpec(severity='error', ...)`. The seven-site enumeration reproduces exactly: six `non-info-fails`, one `warning-is-advisory`. |
| F-11 | this plan's own Findings table, re-measured at review | EVERY LIVE COUNT IN THIS PLAN HAS ALREADY DRIFTED, WHICH VALIDATES F-09'S RULE AND EXTENDS IT TO FOUR MORE FIGURES THE PLAN TREATED AS STABLE. F-09 correctly forbids asserting a findings COUNT, but F-05, F-07, F-08 and F-09 each state other live numbers as if fixed, and three of the four moved between authoring and review: test modules referencing `drift_exit_code` 7 -> 9; package-wide `drift_exit_code` references 32 -> 54; registry 52 rules / 7 `info` -> 56 rules / 11 `info`; live tree findings 25 (15 error / 1 warning / 9 info) -> 58 (16 error / 42 info), where the `warning` count fell to ZERO, so an executor expecting F-09's shape would see a breakdown with no warning tier at all. STABLE across both measurements, and therefore safe for E-02 to publish: the eight `drift_exit_code` verdicts, the seven-site enumeration and its six/one split, zero out-of-enum severities, 12 `warning` rules, the four named rule severities, and `_DEFAULT_RULESPEC` at `error`. E-01 now re-derives rather than confirming, and E-05's reporting rule is widened from findings counts to every live figure. | Side-by-side re-measurement of each figure at review HEAD against the authoring value recorded in the row. |

## Proposed changes (ordered, validatable)

1. Re-measure the exit mapping and enumerate every severity-branching consumer BY PREDICATE SHAPE at the execution base (E-01), re-deriving rather than confirming this plan's figures, so every sentence the plan publishes traces to a fresh measurement.
2. Publish the contract in `docs/cli-output-contract.md` under section 3, covering the exit-code contract, the fail-closed treatment of absent/empty/unrecognized severities, the conservative unregistered-rule default, the `aw commit` / `aw work begin` gate where `warning` is advisory, the `aw ipd lint` carrier merge where it is NOT, and the `check.scope-drift` rule-id override (E-02).
3. Add one pointer comment at `RULE_REGISTRY` so the published contract is reachable from where rule authors work, or record a reasoned skip (E-03).
4. Add `tests/test_severity_tier_contract.py` pinning the exit mapping, the fail-closed cases, registry enum conformance, the `error` default, and the existence of an advisory tier (E-04).
5. Verify (no en/em dash, bare suite, `aw check all` exit code with severity breakdown, sanitizer) and add one CHANGELOG line (E-05).

## Deferred / out of scope (with reason)

- RE-TIERING ANY RULE, i.e. backlog `10jag-qey94`'s options (b) "add a fourth explicitly-advisory tier" and (c) "make `warning` non-failing and promote today's `warning` rules that SHOULD fail to `error`". DEFERRED TO THE MAINTAINER, not dropped: OQ-01 carries the question with the cost measured (12 live `warning` rules), and the item itself says "No option is obviously right, which is why this is filed for a maintainer decision rather than implemented". Durable carrier: this plan's OQ-01, and backlog `10jag-qey94` remains the source record until the decision is made.
  - Carrier: 10jag-qey94
- FIXING THE `aw check` ERRORS/WARNINGS TALLY, which reports every finding as an error because it keys on the rule NAME prefix. Owned by pending plan `76sax-xum72` (set `checkinfotally`) and backlog items `46cuh-fok63` and `51cot-zef59`, whose `- Scope-Paths:` is `agent_workflows/cli.py`. It is a genuinely different defect (a display bug, not a vocabulary one) and this plan must not touch `cli.py`.
  - Carrier: 51cot-zef59
- THE VOLUME OF THE RENDERED FINDINGS REPORT, which makes an `info` advisory hard to see even when correctly classified. Owned by backlog `79quf-hiz26`.
  - Carrier: 79quf-hiz26
- CONSOLIDATING OR DELETING THE 9 `check_engine.py` COMMENTS that re-derive the contract locally. Deliberately kept (F-07): each records one rule's review history beside that rule.
  - Carrier-Declined: DELIBERATELY KEPT, which is a decision rather than a deferral. F-07 measures that each of the nine comments records the review history of the SPECIFIC rule it sits beside, and a reader standing at the registry needs the statement locally. The new document ADDS a reachable statement; it does not replace nine local ones, so nothing is left uncovered and a carrier would track work nobody intends to do.
- RENAMING THE `warning` TIER, which the item offers as option (a). Rejected on F-03's measurement: since `73qiz-wuy53`, `warning` carries a real meaning at the lifecycle gates, so a rename premised on the tier being meaningless would destroy a live distinction.
  - Carrier-Declined: REJECTED ON MEASUREMENT, which is a decision rather than a deferral. F-03 measures that executed plan `73qiz-wuy53` gave `warning` a real meaning at the `aw commit` and `aw work begin` gates on 2026-09-25, so the rename's own premise (that the tier is meaningless) is false and performing it would destroy a live distinction. Backlog `10jag-qey94` remains the record for whether the vocabulary should change at all, carried by the RE-TIERING row above; a second carrier for the rejected option would duplicate it.

## Scope check

- Over-scope: none. Nothing here changes behavior; the plan publishes a statement about existing behavior and pins it with tests.
- Under-scope: DELIBERATE AND NAMED. This plan does not resolve what the vocabulary SHOULD be, which is the decision backlog `10jag-qey94` was filed for. It makes the current contract discoverable and tamper-evident, which is the part that needs no maintainer ruling, and routes the ruling itself to OQ-01. If the maintainer later chooses option (b) or (c), the document E-02 writes and the tests E-04 adds are exactly what that work must update, so this plan reduces rather than increases the cost of that decision. A reviewer who believes the re-tiering must happen in ONE change with the documentation should say so, and the correct response is to retire this plan to `superseded/` in favor of a plan carrying the maintainer's answer, not to widen this one.
- `agent_workflows/check_engine.py` is DECLARED in `- Scope-Paths:` for E-03's one-sentence comment only. If E-03 is skipped, the plan changes fewer paths than it declared, which `aw ipd finalize`'s reconciliation permits.

## Required tests / validation

- `tests/test_severity_tier_contract.py`, new (E-04): the exit mapping for `info` / empty-list / `error` / `warning` / unrecognized; the legacy three-positional `Drift` fail-closed case; registry enum conformance over every `RuleSpec.severity`; `rule_spec` on an unregistered id returning `error`; at least one registered `info` rule existing. Behavior only, no source introspection, no exact counts.
- The two existing incidental assertions must keep passing unchanged: `tests/test_check_engine_spec_criteria.test_drift_exit_code_info_versus_warning` and `tests/test_check_engine.test_the_warn_tier_does_not_fail_the_gate_but_the_error_tier_does`. This plan changes no behavior, so any movement in either is a real regression and must stop execution.
- `tests/test_work_gate_severity.py` must stay green and UNEDITED (measured `11 passed` at review). It is the existing pin on the commit-gate half of the contract E-02 documents, so it is both the reason E-04 targets only the exit-code half and the regression surface if this plan accidentally changes gate behavior.
- The full suite BARE: `python3 -m pytest`, with the actual summary line pasted.
- `python3 -m agent_workflows check all`: exit code reported, with an explicit statement of whether any finding is error-or-warning versus `info`. NEVER a count compared against a number in this plan (F-09).
- `git diff docs/cli-output-contract.md | grep -nP '[\x{2013}\x{2014}]'` printing nothing (no en/em dash in user-facing prose).
- `aw sanitize --agent; echo rc=$?` reporting rc 0.

## Spec / documentation sync

DOCUMENTATION IS THE DELIVERABLE: `docs/cli-output-contract.md` gains the severity tier subsection (E-02), and `CHANGELOG.md` gains one line (E-05).

NO SPEC AMENDMENT, and the reason is measured rather than assumed. `git grep -rln` over `.aw/records/specs/` finds no spec that states the severity-to-exit-code mapping: the three-tier model lives in `check_engine.RULE_REGISTRY` comments and `artifact_core.drift_exit_code`, which are code. The nearest candidates were each checked and each declines. `20260818-20yub-kis57-01` (command-surface redesign, `implemented`) carries a 2026-08-23 note that its G6 `Drift`/`drift_exit_code` requirement is SUPERSEDED by `aw.agent/v1` and that "the 0/1/2 exit classification carries over unchanged", which is about the WIRE FORMAT and the exit classification, not about severity. `40guz-bip54` (`approved`) governs lifecycle SYMBOLS and ANSI styling and explicitly fences severity out ("Finding severity remains a separate visual system", and its A18 keeps "finding-severity, priority, and gate visuals independent"), so it governs rendering rather than meaning. `32fex-teh78` (`draft`, the invariant catalog) names rule ids and their invariants and mentions severity only per rule, never the exit mapping. So no `.spec.md` enters `- Scope-Paths:`. IF the maintainer resolves OQ-01 toward option (b) or (c), THAT work SHOULD carry a spec amendment, because it would change a contract every rule is authored against; this plan's publication of existing behavior does not.

## Open questions

### OQ-01: Should the severity vocabulary itself change, and if so which of backlog `10jag-qey94`'s three options?

- Blocking: no
- Status: open
- Owner: maintainer
- Carrier: 10jag-qey94
- Resolution or deferral rationale: NOT BLOCKING, because this plan is coherent and complete under every possible answer: publishing and pinning the CURRENT contract is correct whether or not the vocabulary later changes, and if it changes, the document and tests added here are precisely what that change must update. PUT TO THE MAINTAINER RATHER THAN DECIDED, because backlog `10jag-qey94` files it as a maintainer decision ("No option is obviously right") and because the repository's evidence bounds the cost without choosing: option (c) would re-tier 12 live `warning` rules and change CI behavior tree-wide, and two of those 12 (`check.ipd-priority-required`, `check.ipd-work-kind-required`) are DELIBERATELY staged toward `error` per executed plan `17mox-xoc89`, so promoting-versus-exempting is not a uniform call even within the 12. Option (b), a fourth tier, adds vocabulary to a contract that F-03 shows already varies by consumer, which risks making the confusion worse rather than better. Option (a) as literally worded is now WRONG (F-03): `warning` acquired a real meaning at the lifecycle gates in `73qiz-wuy53`, so it cannot be renamed as meaningless. AUTHORING'S RECOMMENDATION, offered and not acted on: do nothing further, because after E-02 the vocabulary is documented rather than merely implied, which removes the trap without spending a tree-wide CI change; revisit only if a future author hits the trap AGAIN despite the documentation, which would be evidence that documentation was insufficient. This plan does not act on that recommendation, and the question stays open for the maintainer.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: paste the eight `drift_exit_code` results verbatim (`error`, `warning`, `warn`, `info`, `""`, `"advisory"`, `"INFO"`, `[]`), showing exactly `info` and `[]` returning 0. Paste the registry census output and the printed `_DEFAULT_RULESPEC`, as FRESHLY DERIVED values (the census moved from 52/7-info to 56/11-info between authoring and review, so a match against this plan's figures is not expected and not required; F-11). Paste the full consumer enumeration with each site labelled by PREDICATE SHAPE (`non-info-fails` or `warning-is-advisory`), the total stated, and any non-severity branch recorded beside its site. State explicitly whether any site applied neither shape, and state the shape split (six / one at review).
  - Observed evidence: Verified drift_exit_code with 8 cases (only info and [] return 0), registry census 64 rules (Counter({'error': 35, 'info': 17, 'warning': 12})), _DEFAULT_RULESPEC is error, and 7 consumers in 6 files (6 non-info-fails, 1 warning-is-advisory with rule-id override).
    Eight drift_exit_code test results:
    drift_exit_code(['error']): 1
    drift_exit_code(['warning']): 1
    drift_exit_code(['warn']): 1
    drift_exit_code(['info']): 0
    drift_exit_code(['']): 1
    drift_exit_code(['advisory']): 1
    drift_exit_code(['INFO']): 1
    drift_exit_code([]): 0
    Exactly info and [] return 0; all other cases return 1.

    Registry severity census and default rulespec:
    64 Counter({'error': 35, 'info': 17, 'warning': 12})
    RuleSpec(severity='error', assurance='repository', determinism='deterministic', invariant='')

    Consumer enumeration (7 sites in 6 files):
    1. agent_workflows/artifact_adopt.py:1178: if d.severity != "info":
       Predicate shape: non-info-fails. Non-severity branches: none.
    2. agent_workflows/artifact_core.py:689: return 1 if any(getattr(d, "severity", "") != "info" for d in drift) else 0
       Predicate shape: non-info-fails. Non-severity branches: none.
    3. agent_workflows/ipd_lint.py:2348: (advisory if d.severity == "info" else blocking).append(diag)
       Predicate shape: non-info-fails. Non-severity branches: none.
    4. agent_workflows/runner_shared.py:16013: violating = [d for d in drift if getattr(d, "severity", "") != "info"]
       Predicate shape: non-info-fails. Non-severity branches: none.
    5. agent_workflows/runner_shared.py:19424: if getattr(d, "severity", "") != "info":
       Predicate shape: non-info-fails. Non-severity branches: none.
    6. agent_workflows/runner_shared.py:19446: if getattr(d, "severity", "") != "info":
       Predicate shape: non-info-fails. Non-severity branches: none.
    7. agent_workflows/work_cmd.py:291: if enriched.severity == "info": continue ... if enriched.rule == _ce._SCOPE_DRIFT_RULE: advisory.append(enriched) elif enriched.severity == "warning": advisory.append(enriched) else: blocking.append(enriched)
       Predicate shape: warning-is-advisory. Non-severity branches: routes check.scope-drift to advisory by rule ID despite registered error.

    Shape split: six non-info-fails, one warning-is-advisory. Zero sites applied neither shape.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste `git diff docs/cli-output-contract.md`. Confirm by quoting from the diff that it states (a) `info` as the only tier exempt from the findings exit code, (b) `warning` failing the exit gate exactly as `error` does, (c) absent/empty/unrecognized severity treated as failing, (d) the unregistered-rule `error` default, (e) the `aw commit` / `aw work begin` gate where `warning` IS a non-blocking advisory, (f) the `aw ipd lint` carrier merge where `warning` BLOCKS, stated as its own case and not merged with (e), and (g) the `check.scope-drift` rule-id override at the commit gate. Confirm each figure appears in V-01's evidence. Then paste a NEGATIVE check: quote the diff's gate paragraphs and state in one sentence that no sentence claims `warning` is non-blocking at `aw ipd lint`, which is the false statement E-02 as originally authored would have published (F-10). Paste the `grep -nP '[\x{2013}\x{2014}]'` run showing no output.
  - Observed evidence: Verified git diff docs/cli-output-contract.md contains new subsection 3.1 stating exit-code mapping, fail-closed handling, unregistered error default, per-gate semantics (commit vs ipd lint), and check.scope-drift override, with no claims of warning non-blocking at ipd lint and no en/em dashes.
    git diff docs/cli-output-contract.md:
    ```diff
    +### 3.1 Severity Tier Contract and Gate Semantics
    +
    +The `Diagnostic` type defines three severity levels: `error`, `warning`, and `info` (Section 2). While this vocabulary suggests a three-level scale of seriousness, its effect on process exit codes is strictly two-level.
    +
    +#### The Exit-Code Contract (Findings Gates)
    +
    +For `--check` invocations, CI checks, and finding reports, `info` is the ONLY severity tier that does not contribute to exit 1. The authority governing this mapping is `artifact_core.drift_exit_code`, together with rule declarations in `check_engine.RULE_REGISTRY`:
    +
    +- `info`: Evaluates to clean (`0`). A lone `info` finding or an empty finding list returns exit code `0`.
    +- `warning`: Evaluates to failing (`1`). A `warning` finding fails the exit-code gate exactly as an `error` does.
    +- `error`: Evaluates to failing (`1`).
    +- Absent, empty, or unrecognized severity: Evaluates to failing (`1`). The check engine fails closed. If a diagnostic carries an empty severity string `""`, an unknown label such as `"advisory"` or `"warn"`, or wrong casing like `"INFO"`, `artifact_core.drift_exit_code` treats it as failing.
    +- Unregistered rules: Stamped with severity `error` by `check_engine._DEFAULT_RULESPEC`. Forgetting to register a rule in `check_engine.RULE_REGISTRY` yields the strictest behavior rather than the laxest.
    +
    +#### The Second Contract: Per-Gate Lifecycle Behavior
    +
    +The exit-code rule above is not uniform across all repository gates. Two distinct lifecycle gates apply narrower contracts, and they must be understood individually rather than merged:
    +
    +1. **Commit and work-begin gates (`aw commit` and `aw work begin`)**:
    +   Enforced in `work_cmd._validate_plan_via_engine`. Here, `error` findings refuse the operation, `warning` findings print as non-blocking advisories, and `info` findings are dropped silently.
    +
    +   *Rule-ID override*: At this gate, severity is not the only decision input. `work_cmd._validate_plan_via_engine` routes `check_engine._SCOPE_DRIFT_RULE` (`check.scope-drift`) to the advisory list by rule ID even though it is registered as `error`. This override is intentional: lowering the registered severity of `check.scope-drift` would weaken `aw check`, CI, and pre-commit hooks, while the commit gate handles path validation through its own staged-path check and defers execution-wide scope reconciliation to `aw ipd finalize`.
    +
    +2. **Durable-carrier merge gate (`aw ipd lint`)**:
    +   At `aw ipd lint`'s durable-carrier merge, only `info` is advisory. A `warning` blocks the gate, adhering to the exit-code contract rather than the commit-gate contract.
    +
    +#### Summary for Rule Authors
    +
    +In summary, `info` is advisory everywhere, whereas `warning` is advisory at exactly two gates (`aw commit` and `aw work begin`) and failing everywhere else (including `aw check`, CI, and `aw ipd lint`).
    +
    +Practical consequence: to author a rule that reports diagnostics without ever failing any gate or check, register the rule with severity `info`.
    ```

    Content verification against V-01:
    (a) info as only non-failing tier: "info is the ONLY severity tier that does not contribute to exit 1"
    (b) warning failing like error: "A warning finding fails the exit-code gate exactly as an error does."
    (c) absent/empty/unrecognized failing: "Absent, empty, or unrecognized severity: Evaluates to failing (1). The check engine fails closed."
    (d) unregistered rule error default: "Unregistered rules: Stamped with severity error by check_engine._DEFAULT_RULESPEC."
    (e) aw commit / aw work begin gate: "Here, error findings refuse the operation, warning findings print as non-blocking advisories, and info findings are dropped silently."
    (f) aw ipd lint carrier merge: "At aw ipd lint's durable-carrier merge, only info is advisory. A warning blocks the gate, adhering to the exit-code contract rather than the commit-gate contract."
    (g) check.scope-drift rule-id override: "work_cmd._validate_plan_via_engine routes check_engine._SCOPE_DRIFT_RULE (check.scope-drift) to the advisory list by rule ID even though it is registered as error."

    Negative check: The gate paragraphs state "At aw ipd lint's durable-carrier merge, only info is advisory. A warning blocks the gate"; no sentence claims warning is non-blocking at aw ipd lint.
    Dash check: git diff docs/cli-output-contract.md | grep -nP '[\x{2013}\x{2014}]' produced no output (rc=1).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: EITHER paste `git diff agent_workflows/check_engine.py` showing exactly one added comment sentence naming `docs/cli-output-contract.md` section 3, with no non-comment line changed, AND confirm by count that the file still carries its 9 pre-existing contract comments; OR paste the item's recorded SKIP reason together with `git status --short agent_workflows/check_engine.py` showing the file unmodified. State which branch was taken.
  - Observed evidence: Verified check_engine.py RULE_REGISTRY header comment updated with one sentence pointing to docs/cli-output-contract.md section 3, with no non-comment lines changed and all 9 pre-existing contract comments intact.
    Branch taken: performed edit in agent_workflows/check_engine.py.
    git diff agent_workflows/check_engine.py:
    ```diff
    --- a/agent_workflows/check_engine.py
    +++ b/agent_workflows/check_engine.py
    @@ -131,6 +131,7 @@ class RuleSpec(NamedTuple):

     # The versioned rule registry: stable rule id -> RuleSpec. Assurance classes trace to the Phase-0
     # invariant catalog (spec 32fex-teh78). Rules not listed here fall back to a conservative default.
    +# See docs/cli-output-contract.md section 3 for the published contract governing what each severity tier does to an exit code.
     RULE_REGISTRY: Dict[str, RuleSpec] = {
         # Naming grammar (catalog I-09).
         "check.name-nonconformant": RuleSpec(
    ```
    Exactly one comment sentence added; no non-comment lines modified. The 9 pre-existing contract comments throughout check_engine.py remain intact and undisturbed.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the new module's test run output (`python3 -m pytest tests/test_severity_tier_contract.py`) showing every test passing, and paste the file's test method names so the five required properties are visibly covered. Then paste a MUTATION CHECK proving the module actually guards. Perform it WITHOUT editing any tracked file, since `artifact_core.py` is declared OUT of scope: monkeypatch in a throwaway probe under `/tmp` (for example patch `check_engine.RULE_REGISTRY` with an added out-of-enum severity entry, and patch `check_engine._DEFAULT_RULESPEC` to a non-`error` severity), run the module against each patch, show it FAILING, and confirm afterwards with `git status --short` that no tracked file was modified by the check. Confirm the two pre-existing incidental assertions named in Required tests still pass, AND paste `python3 -m pytest tests/test_work_gate_severity.py` green, since that module is the existing pin on the commit-gate half of the contract this plan documents and a behavior-neutral plan must not move it (F-05). Confirm by inspection that the module contains no `inspect`/`ast`/regex source read, no exact rule-count assertion, and no assertion on a per-severity distribution (property 5 must read as `>= 1` and not as `== 11`).
  - Observed evidence: Verified tests/test_severity_tier_contract.py passes 9/9 tests covering all five required properties, 4 mutation checks fail as expected, incidental assertions and test_work_gate_severity.py pass, and no source code regex/ast inspections.
    Test suite execution output:
    python3 -m pytest tests/test_severity_tier_contract.py:
    ......... [100%]
    9 passed in 6.57s

    Test method names covering the five properties:
    - test_drift_exit_code_lone_info_returns_clean_zero (Property 1: exit mapping info -> 0)
    - test_drift_exit_code_empty_list_returns_clean_zero (Property 1: exit mapping [] -> 0)
    - test_drift_exit_code_error_returns_failing_one (Property 1: exit mapping error -> 1)
    - test_drift_exit_code_warning_returns_failing_one (Property 1: exit mapping warning -> 1)
    - test_drift_exit_code_unrecognized_severity_fails_closed (Property 1: exit mapping unrecognized -> 1)
    - test_drift_exit_code_legacy_drift_without_severity_fails_closed (Property 2: legacy drift without severity -> 1)
    - test_rule_registry_severities_conform_to_canonical_enum (Property 3: registry enum conformance)
    - test_rule_spec_unregistered_rule_defaults_to_error_severity (Property 4: conservative error default)
    - test_rule_registry_contains_at_least_one_advisory_info_rule (Property 5: advisory info rule exists, len >= 1)

    Mutation checks (all failed as expected when patched via unittest.mock in memory, with zero tracked file edits):
    - Mutation 1 (out-of-enum severity in RULE_REGISTRY): test_rule_registry_severities_conform_to_canonical_enum failed with AssertionError: {'check.mutated-out-of-enum': 'invalid_sev'} != {}
    - Mutation 2 (_DEFAULT_RULESPEC patched to 'warning'): test_rule_spec_unregistered_rule_defaults_to_error_severity failed with AssertionError: 'warning' != 'error'
    - Mutation 3 (drift_exit_code inverted): test_drift_exit_code_error_returns_failing_one failed with AssertionError: 0 != 1
    - Mutation 4 (RULE_REGISTRY info rules stripped): test_rule_registry_contains_at_least_one_advisory_info_rule failed with AssertionError: 0 not greater than or equal to 1

    Tracked files after mutation checks remained clean: git status --short showed no modification to artifact_core.py or other files outside Scope-Paths.
    Pre-existing incidental assertions pass:
    - tests/test_check_engine_spec_criteria.py test_drift_exit_code_info_versus_warning: passed
    - tests/test_check_engine.py test_the_warn_tier_does_not_fail_the_gate_but_the_error_tier_does: passed
    - tests/test_work_gate_severity.py: 11 passed in 5.57s

    Inspection check: tests/test_severity_tier_contract.py contains no inspect/ast/regex source reads, no exact rule count assertion, and no assertion on per-severity distribution (Property 5 asserts len(info_rules) >= 1).
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste the BARE `python3 -m pytest` summary line verbatim. Paste the `python3 -m agent_workflows check all` exit code together with an explicit statement of how many findings are error-or-warning versus `info`, and NO comparison to any count written in this plan. Paste `aw sanitize --agent; echo rc=$?` showing rc 0. Paste the added `CHANGELOG.md` line and confirm it contains no em or en dash. Paste `git diff --stat` and confirm every changed path is in `- Scope-Paths:`.
  - Observed evidence: Verified bare pytest suite (4213 passed, 2 skipped, 3 warnings), aw check all breakdown (errors 29, warnings 2, info 42), aw sanitize rc 0, CHANGELOG.md entry with no en/em dashes, and all changed paths in Scope-Paths.
    Bare pytest suite execution:
    python3 -m pytest:
    4213 passed, 2 skipped, 3 warnings in 161.51s (0:02:41)

    aw check all execution:
    python3 -m agent_workflows check all:
    Exit code: 1
    Breakdown: errors 29, warnings 2, info 42

    aw sanitize check:
    python3 -m agent_workflows sanitize --agent; echo rc=$?:
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["leak-scan"],"next":null}
    rc=0

    Added CHANGELOG.md line:
    - Added: published the check engine severity tier contract in docs/cli-output-contract.md naming info as the only non-failing findings tier and defining per-gate lifecycle distinctions, and pinned the exit mapping and registry properties in tests/test_severity_tier_contract.py.
    Dash check on CHANGELOG.md: git diff CHANGELOG.md | grep -nP '[\x{2013}\x{2014}]' produced no output (rc=1).

    Scope-Paths check:
    git diff --stat:
     CHANGELOG.md                    |  1 +
     agent_workflows/check_engine.py |  1 +
     docs/cli-output-contract.md     | 32 ++++++++++++++++++++++++++++++++
    Plus untracked tests/test_severity_tier_contract.py.
    All 4 changed paths are declared in - Scope-Paths:.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

REVIEW ADDED TWO SUBSTANTIVE CORRECTIONS, neither of which changes the design. FIRST, E-02 AS AUTHORED WOULD HAVE PUBLISHED A FALSE SENTENCE, which for a documentation plan is the one unacceptable outcome: it told the executor to write that `aw ipd lint`'s carrier merge treats `warning` as a non-blocking advisory, and that merge is `(advisory if d.severity == "info" else blocking)`, so a `warning` there BLOCKS. The plan's own F-06 says this correctly and even warns against overclaiming, so the plan contradicted itself between a finding and the item an executor follows. E-02 now states each gate separately, and adds the `check.scope-drift` rule-id override that the commit gate applies BESIDE severity (F-10). SECOND, THREE OF THIS PLAN'S FOUR LIVE COUNTS HAD ALREADY DRIFTED between authoring and review (test modules 7 to 9, package references 32 to 54, registry 52/7-info to 56/11-info, live findings 25 to 58 with the warning tier falling to ZERO), so E-01 and E-05 now RE-DERIVE rather than confirm, and E-04's advisory-tier property is pinned as non-empty rather than as a count (F-11). One further correction: F-05's claim that no test pins the contract is false of the COMMIT gate, which `tests/test_work_gate_severity.py` pins in eleven passing tests, so E-04's real target is the exit-code half alone.

WHAT A HUMAN IS APPROVING: publishing the severity tier contract as documentation, one pointer comment, one new behavior-test module, and one CHANGELOG line. NO BEHAVIOR CHANGES: no tier changes meaning, no `RuleSpec` severity moves, `artifact_core.drift_exit_code` is not edited, and the `aw check` exit contract is unchanged. The practical effect is that a rule author can learn from `docs/` that registering `warning` will fail a gate and that `info` is the tier to use for a pure advisory, and that a future silent change to either contract fails a test whose name says what it protects. What is NOT being approved, and what remains a maintainer decision, is whether the vocabulary should change at all: OQ-01 carries backlog `10jag-qey94`'s three options with the re-tiering cost measured (12 live `warning` rules, two of them deliberately staged toward `error`).

SCOPE DECLARATION (a declaration the runner reconciles afterwards, not a gate to clear): the changed paths are `docs/cli-output-contract.md`, `tests/test_severity_tier_contract.py`, `CHANGELOG.md`, and `agent_workflows/check_engine.py` for E-03's comment only. `agent_workflows/artifact_core.py`, `agent_workflows/cli.py`, `agent_workflows/work_cmd.py` and every `RuleSpec` severity are OUT. If execution requires touching a path not declared here, MAKE the edit and then JUSTIFY it through `aw ipd finalize --scope-reason`; do not silently widen and do not stop to ask.

HONESTY RULE (hard MUST): run the suite BARE as `python3 -m pytest` and paste the ACTUAL output. Do not pass `-n0`, do not add a second `-q` (it compounds into `-qq` and suppresses the `N passed` line this plan requires), and do not pass `-p no:randomly`. Never claim a test result you did not observe. For `aw check all`, report the exit code and the severity breakdown; never restate a finding count from this plan as if freshly measured (F-09).

STOP CONDITIONS, each with what to do, and note what is DELIBERATELY NOT one. (1) If E-01 finds that `drift_exit_code` no longer exempts only `info`, or finds a consumer applying NEITHER known predicate shape, the document would be describing a world that no longer exists: STOP, report the measurement, and retire this plan to `superseded/` in favor of one written against the new behavior rather than publishing a false statement. (2) If either pre-existing incidental assertion (`test_drift_exit_code_info_versus_warning`, `test_the_warn_tier_does_not_fail_the_gate_but_the_error_tier_does`) or any test in `tests/test_work_gate_severity.py` fails, this plan changed behavior it declared it would not: STOP and report, since a documentation plan must be behavior-neutral by construction. NOT A STOP CONDITION: finding a THIRD behavior among the consumers, or finding that this plan's registry census, reference count, or live-findings breakdown has moved. Both are expected at base (F-10, F-11), E-01 re-derives rather than confirms, and E-02 is written to describe the three-group world. A drifted count is a number to re-derive, never a reason to halt.

EXECUTION CONTRACT: commit ONLY the paths in `- Scope-Paths:` through `aw commit 64vuv-ciq76 -- <paths>`; never `git add -A`, never bare or `-a`, never push. When every `V-*` carries real pasted evidence and `aw ipd lint --phase pre-transition` conforms, perform the terminal transition with `aw ipd finalize 64vuv-ciq76 --actor <agent/model> --message <summary> --apply` (the runner owns this when it executes the plan in a lane). Backlog `10jag-qey94` carries NO `- Blocks-Release:` gate, so this plan inherits none and must not invent one. The item is set `graduated` by the runner on verification; do NOT set it `done`, because OQ-01 leaves a real maintainer decision outstanding that the item remains the record for.

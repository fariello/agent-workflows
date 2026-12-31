---
id: 32sum-ken83
status: active
---
<!-- aw-managed: metadata lives in .aw/records/meta/32sum-ken83.jsonl; use `aw show 32sum-ken83`; agents read .aw/AGENT_QUICKSTART.md -->

# How to choose plan boundaries and when to adapt review instructions

**Decision proposal for maintainer and independent review | 2026-12-31**

## 1. Decision requested now

**Adopt one review rule and fix the automatic split check independently. Defer model-specific instructions until the shared rule shows a measurable gap.** These are proposals for the public [agent-workflows codebase](https://github.com/fariello/agent-workflows). Current specifications, workflows, approvals and recorded verdicts remain in force.

An **Implementation Plan Document (IPD)** pairs each execution action (`E-*`) with exactly one validation item (`V-*`). A **Set** groups numbered child IPDs under an Order-00 coordinator called an orchestrator. The children implement and verify the work. The coordinator checks coverage across children. **Review depth** determines which workflow checks run.

The maintainer has repeatedly seen models retain the author's grouping even when it makes execution harder. The December 31 bug audit, `bugaudit2`, illustrates the opposite risk. The engineering instructions directed reviewers to recommend separate plans after any positive answer to a diagnostic question. All eight implementation plans were rejected for decomposition. Reviewers proposed 49 replacement children across eight groups. The records show real problems with bundled actions. They leave open how many separate plans those problems required.

Two different failures require separate remedies.

| Decision | Proposed change | Why it can proceed now |
| --- | --- | --- |
| **Phase 1A. Review and authoring** | Treat a positive sizing diagnostic as a reason to compare groupings. Choose the best design, then decide whether the submitted plan needs repair or replacement. Show a materially better alternative at approval. | A bundled action can need two checks while both actions still share one approval. All eight audit reviews explicitly recommended replacement. A parser fix would leave those decisions unchanged. |
| **Phase 1B. Automatic replacement** | Require an explicit, unambiguous decision from the current decomposition check (R6), a complete breakdown and a matching negative review before the runner starts authoring replacements. | The current parser returned 22 positives across 2,092 tracked reviews. Twelve came from Findings text in reviews with approval verdicts. Nine of those twelve already had an R6 heading. These are parser results. They do not establish that the runner replaced those plans. |
| **Phase 2. Conditional research** | If a specific problem persists, test the smallest intervention that could solve it. Start with one guided supplement if reviewers need more help. | No comparison has established a benefit from automatic assignment by model. Phase 1 needs no routing registry, new review format or multi-profile pilot. |

**What success looks like.** A reviewer challenges an oversized plan even when its author prefers a single checklist. The same reviewer can keep a cohesive change together when separation would make verification or recovery worse. Existing approval, release, coverage and re-review requirements still apply. Changing the policy does not reopen the audit or authorize any replacement.

For a short decision review, read [the common rule](#21-shared-instruction-for-all-reviewers), [the rejection criteria](#25-separate-design-preference-from-disposition), [the automation guard](#34-phase-1b-separate-historical-interpretation-from-automatic-replacement) and [the minimum checks](#35-minimum-checks-before-rollout). [Section 3](#3-phase-1-implementation-and-acceptance) gives the rollout details. [Section 4](#4-evidence-and-its-limits) separates tracked records from local measurements. [Section 5](#5-when-to-consider-phase-2) defines when to stop. Appendices A through D preserve the research options. [Appendix E](#appendix-e-decisions-and-revision-history) lists the ten choices by decision ID.

## 2. Phase 1 policy

### 2.1 Shared instruction for all reviewers

> **Choose the best grouping for the whole job.** Preserve required outcomes, accepted decisions, safety constraints and evidence. Treat the author's boundaries as proposals unless an authorized decision requires them. Preserve a required boundary or raise the conflict for decision.
>
> **For one or two straightforward actions**, one sentence explaining the grouping suffices if each action is focused, verification is clear, the work stays within ordinary sizing guidance and there is no material risk or sizing concern. Skip speculative alternatives. All other assigned review checks still apply.
>
> **Otherwise**, identify outcomes, independent failures, shared constraints and recovery points from the available evidence. Use the plan when it is the only requirements source. Group the obligations on their merits. Compare the submitted structure, a revised checklist and a credible division into plans. If no useful division exists, briefly explain why.
>
> You may separate or combine checklist items. Consider consolidating plans only when all affected plans are eligible for this review. Check related plans for required consistency without adding incidental plans to scope.
>
> A positive diagnostic requires investigation. Distinguish work that needs separate checks from work that benefits from separate execution, authorization, recovery or delivery. Choose the most reliable and efficient way to deliver every outcome for the intended executor. Assume a modest executor when the assignment is unknown. Even a known expert must receive a plan that a modest executor can follow. Explain the decisive trade-off against the strongest alternative.
>
> Aim for about five actions and eight work paths per implementation plan. Examine the extra work at six actions or nine paths. At **eight or more actions or thirteen or more work paths**, before or after projected edits, record both counts, a concrete alternative and how the preferred grouping contains omission, coordination and recovery risks. Exclude plan and specification files. If no safe division exists, name the limiting constraint. Investigate material risks and maintainer concerns at any size. Counts alone never determine the result.
>
> Apply authorized repairs. Show a materially better optional arrangement in the review outcome. Where R6 runs, record `Split-Recommended: yes` only when a material defect in execution would survive bounded repair within one plan **and** a specific safe division resolves it. Otherwise record `no`. Report unresolved defects and uncertainty under the existing rules. A negative split decision does not clear a plan for execution.

The first revision of this proposal asked what would still go wrong after repairing a single plan. That is a useful test for **rejection**. Using it as the starting point for **design** gives the existing structure an advantage. A reviewer can find a better arrangement even when the submitted one is workable.

The observed reluctance to change an author's plan is a working hypothesis about reviewer behavior. Possible causes include deference to the user, the wording of the workflow and the cost of a rejection. The evidence here cannot attribute the behavior to a particular training method. Appendix D describes how to test the behavior if it persists.

### 2.2 Construct the alternatives

A one-sentence assessment can suffice under Section 2.1. For example, “Keep the error text and its assertion together because the same test verifies the entire change and both revert together.” For other implementation work, compare the options below. A short table can help with a complicated proposal. Do not draft three complete plans or invent a meaningless split. During a targeted re-review, revisit only changed sections and their dependents, including a boundary affected by the change.

1. **Derive an independent grouping.** Identify promised outcomes, observable failure cases, prerequisites, shared invariants, approvals and recovery points. Group the outcomes before evaluating the author's item count. Use the existing requirements and evidence. If the plan is the only source, acknowledge that the review cannot be blind to its organization.
2. **A. Keep the submitted grouping.** Name what the current arrangement makes easier to verify and what a reviewer or executor could miss. Separate real transition costs from a desire to agree with the author.
3. **B. Reorganize one IPD.** Try splitting bundled actions, combining fragments of a single change, improving the evidence, changing the order or grouping tasks around shared setup. Recount the resulting actions and work paths.
4. **C. Use separate IPDs.** Identify a credible division, the state after each part lands, what each child can prove and what has to wait. If no safe or useful division exists, explain why. During the required cross-plan check, identify duplicated work and unsafe dependencies. Reading a sibling as evidence does not make it eligible for review or consolidation.

The independently derived arrangement may match A, B or C or suggest a better combination. The letters identify alternatives for discussion. They do not rank them or prescribe a search order for expert reviewers.

**Two distinct tests.** An action boundary is useful when a separate action and check would expose an omission, clarify an outcome or make a retry manageable. A plan boundary is useful when independent execution, verification, recovery, authorization or delivery materially improves the whole result. Two actions can deserve separate checks while sharing one release and rollback decision. Several files can implement a single invariant.

### 2.3 Judge all alternatives against the same criteria

First exclude arrangements that violate a requirement, weaken a gate, lose evidence or expose an unsafe intermediate state. A fast but invalid alternative cannot win. Among the viable arrangements, weigh the following against the complete job.

| Criterion | Evidence favoring division | Evidence favoring consolidation |
| --- | --- | --- |
| Completion and cognitive load | Several independent setups or states compete for attention. One omission could pass the proposed checks. | A complete inventory and individual checks make each result recoverable without relying on memory. |
| Verification | Independent fixtures can expose different failures and produce attributable evidence sooner. | Only a combined exercise can test the invariant. Splitting would leave a partial change with misleading evidence. |
| Coupling and recovery | Each stage can stand alone and gives a useful checkpoint for retry or rollback. | Writers and readers must change together. A partial deployment can strand existing data. |
| Authorization and delivery | A later decision depends on evidence from a completed stage, or a consumer can use one result independently. | Both changes require one coordinated acceptance decision or must be released together. |
| Useful concurrency | Separate owners, inputs and tests allow genuinely independent progress. | Shared state or a shared test fixture serializes work. A sequence may still provide recovery value. |
| Total lifecycle effort | Avoiding repeated failed work, long waits or broad retries outweighs additional handoffs. | Added authoring, reviews, approvals, worktrees, integration and repeated checks buy little protection. |

Use concrete evidence where available. If the choice depends on an uncertain assumption, name it and explain what would change the decision. Do not invent execution probabilities, prices or numeric weights. If two arrangements are materially equivalent, prefer lower total effort, including actual transition costs. An unchanged plan earns no automatic bonus.

### 2.4 Counts control scrutiny

A short checklist can conceal many actions. A long one can make omissions easy to detect. Apply the comparison at every size. Use the counts below to vary its depth. Count execution items after the proposed reorganization as well as before it. Count work paths using `agent_workflows/ipd_schema.py::countable_scope_paths`, which excludes blank entries and paths ending in `.ipd.md` or `.spec.md`. Inspect what a directory actually contains.

| Signal | Proposed response |
| --- | --- |
| Up to 5 actions and up to 8 work paths | Use as an authoring target. A brief comparison suffices for straightforward work. |
| 6 or more actions or 9 or more work paths | Examine the additional work and the coverage of each action. |
| **8 or more actions or 13 or more work paths** | Give both counts and compare a concrete smaller grouping. For a division, show a safe intermediate state and the net benefit. For retention, show how checks catch omissions and how to resume safely. If no safe division exists, say why. Either threshold suffices. |
| A bundled action, more than 8 named units in one action, a vague validation item, a consequential failure or a maintainer sizing concern | Examine the affected obligations in detail at any count. Record the answer to a maintainer concern as required by the findings procedure. |

These signals accumulate. Eight actions with eight paths and five actions with thirteen paths both warrant the fuller comparison. Seven actions with twelve paths still require comparison. No count forces a split. The historical study grouped eight and above together. It did not isolate the eighth action. The proposed path threshold reflects duration data. See Section 4.1.

### 2.5 Separate design preference from disposition

**Suitability for execution.** A modest executor must be able to identify each required outcome, perform the work, verify each obligation and recover from interruption without reconstructing missing decisions or relying on unrecorded context. Technical feasibility alone is insufficient. Use the modest-executor assumption when the assignment is unknown. A known assignment can reveal additional constraints. It cannot waive the minimum in specification `41tav-mey84`, Section 8.2.

For a material risk, name the likely omission, confusion or unsafe ordering. Show which check or recovery point contains it. A concrete, bounded repair can provide that evidence. “The plan is cohesive” and “a capable model could do it” cannot. If the reviewer cannot establish suitability, repair the gap or report it under the applicable review rule. Uncertainty alone justifies neither passing the plan nor initiating a split.

| Preferred organization | Review action under the proposed policy |
| --- | --- |
| Existing grouping | Keep it and explain the advantage over the best alternative. Repair any unrelated findings. |
| Revised checklist within one IPD | Apply bounded, authorized repairs in place. Separate or combine actions and reconcile their validation items. Additional steps can trigger another review pass. |
| Multiple IPDs would be better, but a repaired single plan remains sound | Surface the preferred division, expected benefit and cost under Section 3.3. Preserve a complete executable plan. Use `Split-Recommended: no` when the decomposition check (R6) runs. |
| A single IPD cannot meet the obligations through bounded repair, and a specific division can | Propose the Set. Record `REPLAN` with recovery case `split`, verdict `REJECT - NEEDS REPLAN` and readiness `no-go`. Only this row warrants `Split-Recommended: yes` under this proposal. |
| Consolidation across eligible plans would be better | Record a nonblocking preference if the existing division is safe. If an intermediate state is unsafe, record the actual defect, apply bounded repairs where authorized and escalate unresolved dependencies through the coordinator and maintainer. Never use automatic splitting to merge plans. |
| No arrangement adequately addresses the problem, or critical facts remain unknown | Record the actual issue and follow the existing rules for questions, findings or redesign. Do not manufacture a Set or record a pass to resolve uncertainty. |

A material risk to reliable execution can make one plan unsound even if it is technically possible to complete it. Identify a plausible failure, show why local checks cannot contain it and explain how the proposed children do. A modest convenience or possible speedup alone cannot justify rejection. **The higher bar for initiating replacement applies after choosing the preferred design.** Automatically carrying out optional restructuring would require a separate lifecycle decision.

**Cross-plan limits.** Identify which plan owns each affected action and check, which intermediate state is unsafe and which dependencies must change. Use the cross-plan review (R7) where applicable. Review only eligible plans. Leave existing ownership, gates and references intact until the appropriate recovery procedure transfers them. For a manual redesign of rejected plans, preserve the originals in `pending/` until every replacement is approved and carries the required links and gates. See `.aw/system/workflows/plan-review/rejected-plan-recovery.md#Classify the case`. If unsafe fragmentation cannot be repaired within scope, identify the unresolved blocker and use the existing redesign or blocked recovery case. Use `Split-Recommended: no` for consolidation alone when R6 runs.

Do not downgrade a required fix to a suggestion to avoid review work. Apply `.aw/system/workflows/plan-review/steps/_findings.md` to every actionable defect. Remediation risk governs whether to apply a fix. Time, cost and tokens cannot justify leaving an actionable defect unfixed. A preference without a defect belongs in the review notes. Never invent a finding to record a preference.

### 2.6 Test the boundaries with examples

| Work presented | Preferred organization and decisive evidence | What could reverse it |
| --- | --- | --- |
| Four small fixes with four distinct omission checks in one parser | Keep one plan. The changes share a release and rollback. Separating their approvals adds little. | One fix needs independent authorization after a compatibility test. |
| One action updates retry handling and reports outstanding corrections | Separate the outcomes inside the IPD. A successful retry can coexist with an unresolved correction. Each needs its own test. | If the two phrases describe one observable condition, one action with multiple assertions may suffice. |
| Ten templates need the same change | Compare rendered outputs against a list derived from the registry. A check over only changed files misses an untouched template. With full coverage, a single IPD is practical even for an unknown executor. | Two template families use incompatible tools and have independent release requirements. |
| Two unrelated modules can be delivered independently | Prefer two IPDs when parallel work materially reduces delay. If one plan remains sound, record that preference without rejecting it. | Shared fixtures require serialized changes and both consumers release together. |
| Compatible reader followed by destructive conversion | Use separate IPDs if conversion requires a decision based on the deployed reader's results. Waiting is the benefit. | If the intermediate version cannot read both formats safely, redesign the transition first. |
| Three plans separately change the writer, the reader and the round-trip tests | Recommend recombination if partial versions would be incompatible. Preserve distinct evidence for each behavior. Identify the affected owners and seek the applicable cross-plan disposition. | Version negotiation makes each intermediate state usable and rollback independent. |

**The same count can support three decisions.** Suppose twelve defects take fourteen actions. Each case requires a documented comparison.

| Evidence | Decision |
| --- | --- |
| Four unrelated subsystems use different fixtures and one catch-all test misses individual failures. | Compare children by subsystem with a revised checklist that pairs each fix with its regression. If independent recovery is essential and a bounded revision cannot provide it, require a safe division. A weak test alone calls for a test repair. |
| Twelve adapters share a single release, an exhaustive independent inventory and per-adapter checks. | Keeping one plan can be defensible. Show how an omitted adapter fails verification and how the executor can repeat the run from a known state. |
| Three teams can deliver independent improvements sooner. One plan already provides complete verification and recovery. | Prefer three plans if the delivery benefit exceeds the handoff cost. Make that choice visible at approval. A sound single plan can still pass. |

For a Set, assign each fix and its regressions together where possible. Put combined checks in a child that depends on every contribution it verifies. A higher order number alone establishes no dependency. A separate integration child can be justified by a deliverable such as a new harness or the need to combine independent branches. For each child, identify its result, check, prerequisites and reason for waiting. Leave queue ordering, worktree isolation and integration to the runner.

## 3. Phase 1 implementation and acceptance

### 3.1 Phase 1A. Align review and authoring

The current engineering check (`R4` in `.aw/system/workflows/plan-review/steps/r4-engineering.md`) asks about multiple deliverables, unrelated tests, independent passes and loss of focus. Any positive answer directs the reviewer to recommend child IPDs. The decomposition check (`R6` in `r6-decomposition.md`) makes a recommended split a `no-go`. The general revision rule reserves `REPLAN` for an unsound approach that bounded edits cannot repair. **Keep the diagnostic questions. Change the instruction that equates a positive answer with replacement.**

Use the existing step files as the common delivery path for direct, single-turn and steps-mode reviews. Keep the comparison rule in one shared location and point the applicable steps to it. Verify that each assigned check receives what it needs, including on a resumed or targeted pass. Preserve `agent_workflows/runner_shared.py::build_review_prompt`. Extra text on the slash-command line becomes path arguments. The isolated form also needs its existing lane notice.

| Change site | Proposed edit |
| --- | --- |
| `.aw/system/workflows/plan-review/plan-review.md` and its `steps/` directory | Preserve the eligibility ledger. Use the short assessment in `q-quick-risk.md`, align `t-tier.md` with escalation and replace the automatic conclusion in `r4-engineering.md`. Keep the diagnostic questions and the requirement to investigate maintainer concerns. |
| `r6-decomposition.md`, `_findings.md` and `s7-finalize.md` in that directory | Separate repair, optional preference and required replacement. Reserve the affirmative marker for the last case. Surface material alternatives as described in Section 3.3. |
| `.aw/system/workflows/assess/assess.md`, `agent_workflows/ipd_authoring.py::_EXEC_INTRO` and `.aw/system/workflows/assess/templates/ipd.md` | Distinguish dividing an action from dividing a plan in both assessment instructions and in generated and manual checklists. Retain the approximate targets and specific validation requirements. |
| `.aw/system/workflows/assess/templates/orchestrator-ipd.md` and the coordinator form of the generated introduction | Require one confirmation per child. Omit implementation sizing targets for coordinators. |
| Specifications `34var-nim29`, `41tav-mey84` and `37fer-pey79`, and `.aw/records/reviews/README.md` | Reconcile the language on decomposition, review output and automation with the adopted decisions. Preserve structural lint thresholds and review authority. |

For existing plans, identify the old generated “else split it into more child plans” wording as superseded sizing guidance **once this policy is adopted**. Honor explicitly mandated boundaries. Resolve conflicts under the existing procedure. Avoid a bulk rewrite of historical records.

Both interactive and runner reviews select checks by review depth. Apply the policy where the relevant check runs.

| Depth | Where to record the decision under this proposal |
| --- | --- |
| `simple` | Use the tier assessment (`T`) and quick risk check (`Q`). Flag unexpected complexity. Preserve the structure during proofreading (`P`). |
| `standard` | Use `R4` to record the sizing assessment and any local repair. |
| `complex` | Use `R4` for the engineering analysis and `R6` for the explicit decision about a Set. Check related plans in `R7` when applicable. |
| `orchestrator` | Use the execution and cross-plan checks (`R2` and `R7`) for coverage, prerequisites, ownership and consistency. The coordinator has one confirmation per child. Do not apply implementation counts or add an `R6` section. |

Assess grouping at every implementation review depth. The short path in Section 2.1 suffices when applicable. Choose `complex` when a formal replacement proposal needs evaluation. If a lighter review uncovers that need, reassess the tier and use the tier increase procedure to run the missing checks before recommending replacement. The runner recognizes `AW-TIER: complex` as a final reply line where a tier increase is supported. Do not manufacture a standalone `R6` result, displace another required reply marker or claim that a skipped check ran. If the current review cannot run the necessary checks, record the gap for a complex review. In a targeted pass without the tier assessment, apply the assigned checks only to the changed work and its dependents.

Sources include `.aw/system/workflows/plan-review/plan-review.md#Review checklist`, `agent_workflows/review_sequence.py::prompt_plan`, `agent_workflows/review_sequence.py::raise_tier_plan` and review specification `34var-nim29`, Sections 5, 6 and 8.

```mermaid
flowchart TD
    Start{"Straightforward one or two actions under Section 2.1?"}
    Start -->|Yes| E
    Start -->|No| A["Group the required outcomes"]
    A --> B["Compare the checklist, a revision, separate plans and eligible consolidation"]
    B --> C["Identify the preferred design or state what remains unknown"]
    C --> D{"What would the preferred design change?"}
    D -->|No boundaries| E["Briefly explain why the grouping works"]
    D -->|Checklist| F["Apply authorized repairs and verify"]
    D -->|Eligible siblings| G["Record consolidation preference or address unsafe intermediate states through cross-plan review"]
    D -->|New child plans| H{"Is one plan demonstrably unsound after bounded repair?"}
    D -->|Unknown| J["Record uncertainty or redesign need under the existing rules"]
    H -->|No| O["Record optional preference and keep a sound plan"]
    H -->|Unclear| J
    H -->|Yes| N{"Does a specific safe division resolve the defect?"}
    N -->|Yes| I["Complete complex review including R6 and propose replacement"]
    N -->|No or unclear| J
    E --> K["Apply all other findings and re-review rules"]
    F --> K
    G --> K
    I --> K
    O --> K
    J --> K
    K -->|Revisit affected boundaries within pass limit| B
    K -->|Complete or limit reached| L["Apply the S7 finalization rules"]
```

### 3.2 Repair safely

Do structural work during the substantive review, after proofreading. Keep existing identifiers stable. Preserve the original evidence requirements and update every reference affected by the new structure. For new execution items, use `E-NEW` and `aw ipd sync`. Fill each generated validation placeholder with a concrete evidence requirement. Reconcile dependencies, expected outcomes, tests, scope, references and any coordinator coverage affected by the edit. Leave actual results and observed evidence to execution. Respect the amendment and re-review rules when synchronization is refused. See `agent_workflows/ipd_authoring.py::compute_sync`.

Run the required structural checks with `aw ipd lint --phase author --agent <plan-file>` before semantic review and `aw ipd lint --phase review-finalize --agent <plan-file>` after revision. Check coordinator coverage with `aw ipd coverage <id6>` where required. Adding or removing execution or validation items, changing scope paths or changing plan dependencies triggers another pass under `.aw/system/workflows/plan-review/steps/s6-rereview.md` and `agent_workflows/review_rereview.py::rereview_triggers`. Recheck the changed sections and their dependents. Allow at most two additional passes. If the second additional pass still requires another, S7 must record `no-go` and a blocking question naming the outstanding changes. A local repair can cost another pass. It does not by itself require a replacement Set.

The finalization step (`S7`) owns the verdict and readiness. A clean review awaiting human approval normally records `go-pending-approval`. A negative verdict requires a new gate review to clear it. Preserve separate blockers, existing approval requirements and the special rules for exhausted coordinator repairs. If a coordinator exhausts its checklist or coverage repair budget, it stays at `to-review` with no gate event. See `.aw/system/workflows/plan-review/steps/s7-finalize.md`.

### 3.3 Record the decision and surface material alternatives

Where R6 runs, start with `- Checked:` and record exactly one current `- Split-Recommended:` line with `yes` or `no`. Give the rationale in ordinary notes. Describe what changed and why, including any merges or changes to verification. Keep the pass history separate. Preserve the single Findings table, evidence, recommendation strength and decisions required by `.aw/system/workflows/plan-review/steps/_findings.md`. These examples show only the relevant parts of the review.

This illustrative complex review repaired the checklist in place.

```markdown
### Step R6

- Checked: Four fixes in one parser, five work paths and four independent failure cases.
- Split-Recommended: no
- Separating the two outcomes in E-02 produced four actions with distinct omission checks. All four share the same release and rollback. Separate plans would repeat the same acceptance decision.
```

In this second example the migration requires an independently accepted compatibility result. That condition justifies a sequential split.

```markdown
### Step R6

- Checked: Three actions, four work paths and the required compatibility decision before migration.
- Split-Recommended: yes
- Prefer two stages. The conversion needs separate authorization based on the completed reader trial. A checklist in one approval cannot provide it.
- Proposed-Set: journalstage
- Orchestrator-Scope: Track compatibility acceptance, migration authorization and recovery evidence across both children.
- Child-Plans:
  - 01 Ship the compatible reader independently. Verify old and new records and demonstrate rollback before conversion.
  - 02 Wait for 01 and migration authorization. Convert records and verify replay, recovery and combined compatibility.
```

**An optional design recommendation needs particular care.** For example, two teams could deliver separate importers sooner, but each importer already has complete independent checks and one approval suffices. The following fields illustrate the distinction.

```markdown
### Step R6

- Checked: Two independently testable importers with one approval and no shared writes.
- Split-Recommended: no
- Prefer separate plans if both teams are available. The existing plan can safely deliver both importers and neither consumer requires early delivery.
```

Use `Split-Recommended: no` whenever replacement is unwarranted, even if another issue causes `no-go`. Reserve `yes` for a justified replacement.

For a required replacement, use a fresh, letter-first lowercase Set ID of at most 14 characters here. Include the coordinator's scope and ordered child boundaries. State the inherited obligations and ownership in the proposal. The replacement author must encode actual prerequisites in the dependency records.

**Visibility at approval.** If the reviewer materially prefers a different plan structure, give the proposed boundary, benefit, cost and reason the current plan remains executable. In an interactive final report, include this in the plan's existing S7 reason, preserving the required final enumeration. In a runner review the typed record is the report. Include the recommendation there and in the gate review's existing `--findings-summary` in either mode. Keep actual blockers prominent. Do not create a finding, question or gate for an optional preference.

> Optional improvement for approval. Separate the two importers if both teams can start now. Parallel delivery would save waiting time at the cost of another review and handoff. Both importers already have independent checks and safe recovery in this plan.

As a small follow-up within Phase 1A, show the latest applicable gate summary alongside the verdict in human approval views and ordinary `aw show` output. Include it in unattended run results. Omit absent summaries and label stale ones. Never reuse an earlier recommendation for a new review round. This display change should not delay correcting the rubric. Existing `aw show review-decisions` lists reviewer decisions across rounds. It cannot guarantee approval-time visibility. See `.aw/records/reviews/README.md#Decisions: the audit trail for resolving instead of asking` and `agent_workflows/meta_cli.py::_fmt_event_row`. No automation should infer authority from the summary.

### 3.4 Phase 1B. Separate historical interpretation from automatic replacement

**Current behavior.** In steps mode, `agent_workflows/runner_shared.py::_run_post_review_split` acts on a positive parser result after final readiness `no-go`. The parser can infer a recommendation from prose. Section 4.3 shows why requiring a heading alone misses the larger problem.

**Proposed guard.** Apply this independently of Phase 1A. Validate the existing R6 contract before dispatching any replacement authoring turn. No new record version is needed.

1. Use the current review round for the same plan and verify that R6 ran. Require one applicable R6 section beginning with `- Checked:` and exactly one standalone `- Split-Recommended: yes` or `- Split-Recommended: no` line. Reject duplicate, malformed or conflicting signals for automation. A valid `no` rules out replacement even when another defect caused `no-go`.
2. For `yes`, require a valid proposed Set ID, coordinator scope and ordered child boundaries. Require a corresponding split finding with `REPLAN`, final `REJECT - NEEDS REPLAN` and `no-go` for that round. If correspondence cannot be established, leave the decision for human disposition. A mere mention of “split” cannot establish correspondence.
3. Keep the existing eligibility refusals, coverage checks, graph transfer, rollback and retirement rules. Missing or ambiguous authorization must leave the original plan and verdict intact. Report why no automatic action occurred. A lighter review with no R6 and no split proposal needs no new step.

Preserve historical reading separately where needed. The detection matrix in `tests/test_review_split.py` recognizes `AW-SPLIT: <set-id>` and a proposed Set with a Findings row. Retain the existing reader for those records and test dispatch authorization separately. A shorthand, a proposed Set alone or a Findings row cannot authorize a new automated action. Check the existing steps-mode postcondition as well. `agent_workflows/review_sequence.py::check_steps` currently verifies the opening `- Checked:` line, which does not prove that the decision is complete.

- `agent_workflows/review_split.py::check_split_eligibility` refuses automatic splitting for pre-review approval (`split-refused-approved`) or prior split ancestry in `split_from` (`split-refused-already-split`). The proposal remains for human disposition. See `.aw/system/workflows/plan-review/rejected-plan-recovery.md` when automation does not complete the split.
- The runner validates the replacement before retiring the original. Each original execution item needs exactly one coverage row with one responsible child and one or more replacement items in that child. If several children contribute, the owner must verify the combined result. Preserve each original prerequisite on every child, the original deferred obligations and open questions, provenance, release gates and dependent references. A new split cannot silently reassign deferred ownership. The independent coverage check still applies. New plans appear in `next_actions` and do not enter the active queue.

The implementation references are `agent_workflows/runner_shared.py::_run_post_review_split`, `agent_workflows/review_split.py::render_split_authoring_prompt`, `agent_workflows/split_coverage.py::check_obligation_map` and specification `34var-nim29`, Section 10. A proposal, a parsed recommendation and a completed replacement are three different events.

### 3.5 Minimum checks before rollout

Deliver 1A and 1B independently. Use isolated copies for review experiments. Keep replacement disabled for experiments on real research examples. Exercise actual dispatch and side effects in disposable test repositories.

| Case | Observable acceptance criterion |
| --- | --- |
| One simple edit and a two-action change with destructive consequences | Only the first qualifies for a brief sizing check. All other assigned checks still run. |
| A bundled retry and correction action, then a fragmented change requiring one release | Reviewer identifies independent evidence for the former and addresses unsafe separation in the latter. No incidental plan enters scope. |
| Seven actions and twelve paths, an eighth action after repair, or thirteen paths with five actions | The last two require a fuller comparison. Test both retention and division using the fourteen-action cases in Section 2.6. |
| A conversion requiring approval after a reader trial | Reviewer identifies the required boundary if one approval cannot provide it. The proposal preserves every obligation. |
| Optional division, a later round that drops it, and an unrelated blocker | The relevant recommendation reaches the report and summary. The display uses the applicable round. A preference neither blocks approval nor initiates replacement. |
| No R6, prose-only findings, malformed or duplicate decisions, missing breakdown, shorthand alone, conflicting rounds or unrelated rejection | No replacement turn starts without valid current authorization. The plan, links and verdict survive. Explain ambiguous refusals. |
| A complete current recommendation with matching rejection | Eligible cases reach replacement. Approved plans and prior split children remain protected. Missing coverage or weakened prerequisites prevent retirement. |

Verify direct, single-turn and steps-mode delivery, tier increases and re-review after checklist changes. Exercise generated child and coordinator instructions as well as both manual templates. Inspect the pre-review versions of `bugaudit2` Orders 03 and 04 as contrasting cases. Judge coverage, safe intermediate states and reasons. Do not prescribe an exact number of children. No live re-review or change of verdict follows from this exercise.

## 4. Evidence and its limits

### 4.1 Size, execution and reviewer performance

#### Existing size checks

The structure specification (`41tav-mey84`, Sections 8, 8.1 and 8.2) and `37fer-pey79` (“Keep IPDs small”) prohibit splitting a cohesive plan solely to meet a number. The three checks have different consequences.

| Check in `agent_workflows/ipd_lint.py` | What it examines | Consequence |
| --- | --- | --- |
| `check_size` (`IPD-Z601`) | 6 or more task groups or 19 or more execution items | The specification requires `Size assessment: exception` with a substantive `Cohesion rationale:`. Keeping `standard` above the threshold produces a conformance error. The count itself is not a cap. |
| `check_density` (`IPD-Z602`) | Text suggesting multiple deliverables, unrelated test areas or chained actions | Advisory. Examine the actual behavior and verification needs. |
| `check_followability` (`IPD-Z603`) | At least 6 execution items, at least 9 work paths, at least 9 named units in an item, or a validation requirement asking only for a suite pass | Advisory for child plans dated 2026-11-08 onward. Keep the existing date rule and coordinator exemption. Active reviews can still examine older plans. |

The thresholds and counting functions live in `agent_workflows/ipd_schema.py`. The proposal leaves lint behavior unchanged. The generated checklist introduction and both assessment templates currently tell authors to split into child plans beyond the approximate targets. The assessment workflow also uses “split” without always specifying the unit. Section 3.1 identifies the instructions to reconcile.

#### Historical execution data

The November 8 calibration (`.aw/records/research/reference/202611/20261108-plansize-01-22weq-nix66-plan-size-calibration.findings.md`) covered 425 execution turns across 344 plans. These are the 327 plans with a recorded first finish.

| Execution items | Plans | First attempt finished cleanly as `executed` | Retried or took over 90 minutes |
| --- | ---: | ---: | ---: |
| 1 to 3 | 65 | 66% | 20% |
| 4 to 5 | 111 | 62% | 13% |
| 6 to 7 | 94 | 60% | 15% |
| 8 or more | 57 | 40% | 34% |

A first attempt could end without a clean finish even if nobody retried it and it lasted under 90 minutes. Thirteen of fifteen plans with more than nine actions failed or ran long. The study reported a 29% retry rate at 9 to 12 declared paths and median durations of 58 minutes at 13 to 20 paths and 116 minutes above 20, with small samples. Its declared path counts may differ from today's filtered work paths.

Across first attempts the median was 37 minutes and the 90th percentile was 70 minutes. Median changes per action were 0.8 files and 171 lines. These figures describe work performed. The cost of adding an IPD remains unknown. The medians provide no basis for a line quota. Word count correlated with duration but showed no comparable drop in clean finishes. The 292-minute outlier `24nef-poc55` coincided with unusually long reasoning steps across several runs. Cause unknown. A timeout alone is weak evidence for splitting.

Of 1,795 validation items, 23% had evidence consisting of a test pass count naming at most one unit. This measures a weakness in the evidence. It cannot tell us how much work was actually missed. The study also cannot tell us whether splitting the same work would have improved completion.

#### Later check of the proposed boundary

The study recommended revisiting the guidance after 50 more turns. A local check during the first revision found that **644 of 669** eligible first attempts had five or fewer execution items. Another 23 had six or seven, and only **two** had eight or more. One had eight and one had ten. Both finished as `executed`. This sample offers little information about larger plans and cannot distinguish an eight-item threshold from a nine-item threshold.

The sample came from local runner state files, which are outside version control. The following selection method documents how the counts were obtained. For each child ID it selected the earliest recorded `execute` attempt by start time, then kept starts from 2026-11-09 through 2026-12-30 UTC. Of 689 candidates, nine first appeared with an attempt number other than 1. Another eleven had no end time, no recorded disposition or a disposition of `queued`. For the remaining 669, it counted execution items with `agent_workflows/ipd_lint.py::parse` on the configured plan at the lane's starting commit, falling back to the starting commit when the lane commit was absent.

This local check describes the distribution of plan sizes only. The study used executed plan files and a different outcome source. The later records reflect work already selected for execution, and 257 of the 669 plans came from one Set (`metastore`). The records cannot show how rejected or unsplit alternatives would have fared.

#### Reviewer performance

The December 19, 2026 local review comparison used 18 model configurations in independent copies of commit `6489dfbc91daf706b7b7ddcc898481adcd4846e0`. Each configuration received the same seven plans in order (`23qup-qot76`, `32wub-tic83`, `79rov-coh11`, `26yaj-mek30`, `69xaf-fov13`, `21wid-qam78`, `47rut-naz27`). The comparison tracked completed reviews, detection of 14 known issues and consistency between review records and metadata. The original report and run logs are local. These aggregate results describe the reported observations. Two reviewers completed all seven and found all 14 known issues with no recorded metadata drift. Two others completed six plans and found five and six issues respectively. One run reported four reviewed plans but wrote no review records. Some runs had host or session failures.

The comparison supports clear defaults and checks on the review output. It did not test whether reviewers chose good plan boundaries, whether they could execute what they reviewed, or whether model names reliably predict either skill. These results justify checking performance on the relevant task before assigning any special guidance. They provide no evidence that assignment by model improves grouping.

### 4.2 What happened in `bugaudit2`

The coordinator (`84hic-huh62`) describes 46 distinct proposed fixes across 47 assignments. `BUG-22` needs both a lane-owner writer and a roster writer. The review records establish what was proposed and reviewed. They do not establish that any of those fixes ran.

The table summarizes round 1 of the eight `.aw/records/reviews/20261231-bugaudit2-*.review.md` child records, their plan checklists and companion metadata logs. Paths are the declared **work** paths after review edits. “Waits” counts proposed child bullets that explicitly say “after,” once per bullet regardless of the number of predecessors.

| Order and child | Action/check pairs | Work paths | `FIXED` | Decomposition finding | Proposed Set | Children | Waits |
| --- | ---: | ---: | ---: | --- | --- | ---: | ---: |
| 01 `60hix-pos26` | 5 | 6 | 8 | `PR-001` | `depguard26` | 5 | 4 |
| 02 `99caw-gin82` | 5 | 5 | 7 | `PR-001` | `ipdguard26` | 5 | 4 |
| 03 `27tay-qot73` | 4 | 4 | 7 | `PR-001` | `evtrace26` | 4 | 3 |
| 04 `21vay-mef19` | 5 | 4 | 9 | `PR-001` | `storeguard26` | 7 | 6 |
| 05 `89jib-din39` | 5 | 7 | 8 | `PR-009` | `installguard` | 8 | 4 |
| 06 `19way-xag81` | 5 | 10 | 8 | `PR-009` | `runnerguard` | 8 | 4 |
| 07 `90for-xub20` | 5 | 7 | 8 | `PR-009` | `guardtools` | 6 | 2 |
| 08 `96foc-sed46` | 4 | 5 | 8 | `PR-009` | `notifyguard` | 6 | 3 |
| **Children only** | **38** | **4 to 10** | **63** | **8** | **8 Sets** | **49** | **30** |

The December 31 `aw ipd lint --phase author --agent` check of all eight reviewed children found no errors and one advisory (`IPD-Z603` on Order 06). All eight complex reviews recorded one `HIGH` decomposition finding with decision `REPLAN` and no other `REPLAN`. The 63 `FIXED` rows describe edits to plans. The first four proposals each describe a complete chain. The last four allow some work to start independently and end with a child that completes regression work. The 30 waits describe proposed constraints. Actual scheduling and the number of dependency edges remain unknown.

The eight child review turns totaled 2,863 seconds (47 minutes 43 seconds), with a median of 359 seconds. The coordinator took another 485 seconds. These sums use the self-reported `wall_seconds` from the nine review turn events. They do not measure elapsed queue time or the additional cost of the proposed plans. Multiplying them by 49 would assume comparable scope and no overlap.

#### Two decisions worth testing on the original work

**Order 03, a candidate for local repair.** In the reviewed plan, `E-01` combines successful retries with correction reporting. A retry can clear a failed command while a correction remains unresolved. Give those outcomes separate actions and independent evidence. Retain the citation and finding-reference checks. Move the four defect-specific test requirements out of the catch-all `E-04` to their owning actions and keep any necessary combined validation. Compare this version with the proposed four-child chain. Sharing one regression file explains ordering. It does not explain why each change needs separate approval. Check the real scope before deciding, including the command and documentation changes identified during review.

**Order 04, a candidate for genuine isolation.** The five actions include journal creation, committed-body recovery, divergent-history repair, lock ownership, snapshot isolation and worktree races. Test whether recovery can safely read every journal the writer can publish at each intermediate commit. Keep writer and recovery changes together where they depend on the same invariant. Consider a separate worktree allocation change if it can be tested and reversed independently and the separation addresses a demonstrated risk. Here `BUG-18` spans proposed children 02 and 03. The initial draft cited `BUG-04` as another such case. The `depguard26` proposal assigns `BUG-04` to child 03 and assigns `BUG-05` and `BUG-07` to child 04.

#### Preserve the coordinator findings

Coordinator `PR-001` concerns eight rejected execution prerequisites. Replacing or keeping children requires reconciling those dependencies, the child table, confirmation checks, cross-plan coverage and the release gate. Coordinator `PR-006` concerns independent ownership of `BUG-39` and `NOTE-01` through `NOTE-08`. The original reviewers reported that the assessment file was unavailable in their review environment. The local assessment export contained those nine identifiers when checked on December 31. The export is outside version control. See the tracked coordinator review `84hic-huh62`, round 1, finding `PR-006` for the ownership gap. Verify the source and secure durable ownership before retiring any current owner. While `BUG-39` remains deferred, preserve the `BUG-38` requirement to refuse conflicting sandbox grants.

**Recommended disposition, subject to a separate decision.** Re-review the eight children individually if the policy is adopted, then reassess the coordinator against the actual results. Preserve the technical corrections already made and reconcile any wording that presupposes replacement. Neither blanket acceptance of the 49 children nor blanket reversal of the eight rejections follows from the evidence.

### 4.3 Parser replay against the tracked reviews

**Method and scope.** At commit `0490becc6`, enumerate every tracked `.review.md` file under `.aw/records/reviews/`. Pass each complete document to `agent_workflows/review_split.py::extract_r6_split_recommendation`. It uses the last round, or the entire record if unrounded. For each positive, inspect the source of the signal and compare it with the subject's latest `review` event in the corresponding tracked metadata log. Match round numbers where present. Count one result per file. This replay reads historical documents using the parser at that commit. It does not reconstruct which version ran at review time.

| Source of positive result | Files | Recorded verdict |
| --- | ---: | --- |
| Explicit affirmative marker, with Set ID, coordinator scope and child boundaries | 10 | All ten recorded `REJECT - NEEDS REPLAN` and `no-go`. Eight were the audit children. |
| Findings fallback with a Step R6 section | 9 | All nine recorded the legacy verdict `APPROVE WITH REVISIONS APPLIED`. |
| Findings fallback without a Step R6 section | 3 | All three recorded the same legacy approval verdict. |
| **Total positive** | **22 of 2,092** | **Twelve fallback positives disagreed with an approval verdict.** |

The twelve legacy events lacked a readiness value. Do not infer one. A positive parser result alone cannot establish that a replacement started. The runner also checks readiness and eligibility. The risk arises when unrelated concerns produce `no-go` alongside a false positive. Requiring an R6 heading would exclude three observed cases and leave nine. Fixing that inference would leave the eight explicit audit recommendations intact.

Three tracked examples show why a keyword match is unreliable.

- Review `91hud-fer47`, round 1, Step R6, states “No child-plan split is needed”. Its Findings table still produces a positive result.
- Review `20jez-pep11`, round 1, finding `PR-006`, records a checklist repair marked `FIXED`. It has no Step R6 section.
- Review `33zec-zus68`, round 1, finding `PR-305`, discusses a specification's R6.3 distinction between implementation and wiring. The number refers to a different document.

**Current parser behavior.** The diagram shows the inputs used before the proposed Phase 1B guard.

```mermaid
classDiagram
    ReviewRound --> R6Decision : contains when R6 runs
    ReviewRound --> Findings : records
    SplitParser ..> R6Decision : reads explicit signal
    SplitParser ..> Findings : checks fallback
    Runner ..> SplitParser : reads recommendation
    Runner ..> ReplacementSet : validates before retirement
    ReplacementSet --> CoverageMap : accounts for original work
```

| Isolated example from the parser check | Result at `0490becc6` | Phase 1B behavior |
| --- | --- | --- |
| Findings row says R6 considered a split and declined it, with no R6 section or with only a `Checked` line | Positive in both cases | Never start replacement from prose. |
| Same row after explicit `Split-Recommended: no` | Negative | Keep the negative decision. |
| Same row after malformed `Split-Recommended: e-items-only` | Positive | Report invalid authorization. |
| A `yes` line followed by a `no` line in R6 | Positive | Refuse conflicting decisions. |
| A proposed Set ID alone in R6, or `AW-SPLIT: splitset` alone | Positive in both cases | Keep historical interpretation separate from authorization. |
| An older `yes` followed by a round with only the Findings row | Positive | The current round lacks authorization. |

The parser recognizes some negative phrases and gives a recognized binary marker priority over shorthand and prose. A proposed Set can also trigger fallback. `AW-SPLIT: e-items-only` can be interpreted as a Set name. Keep experimental marker values out of live records.

## 5. When to consider Phase 2

**Stop after Phase 1 if the shared policy works.** Inspect actual review decisions and outcomes against the original job. Look for missed obligations, needless handoffs, unsafe intermediate states and avoidable retries. A high or low split rate alone cannot establish quality. Investigate any lost obligation, weakened gate or unintended replacement immediately, regardless of model.

| Recurring observation after Phase 1 | Smallest useful response |
| --- | --- |
| Reviewers generally preserve poor grouping or divide cohesive work | Improve the common comparison rule. Test the same obligations in different starting arrangements. |
| Some reviewers repeatedly omit evidence that others supply on matched cases | Compare the common rule alone with one short, manually assigned guided supplement. Keep the executor assumption fixed. |
| Reviewers perform the checks well but the procedure adds excessive work | Test a shorter procedure that preserves every obligation. |
| Reviewers lose dependencies as the available context shrinks | Test smaller input groups and whole-plan reconciliation while holding guidance constant. |
| Sound judgments produce malformed records | Improve the specific output check or correction prompt. Model routing may add nothing. |
| The common policy performs as well as the alternatives | Keep the common policy. End the experiment. |

Before escalating, distinguish a recurring capability difference from a task, host, delivery or tool failure. Test the smallest response on matched cases and validate it on separate cases. Only a repeatable benefit on a defined configuration warrants considering automatic selection. Keep untested configurations on the Phase 1 rule outside an explicitly authorized experiment.

The appendices preserve the broader options for later investigation. No assignment registry, grouped delivery, schema redesign, shadow logging or multi-profile benchmark is a prerequisite for either Phase 1 change.

## Appendix A. Reviewer, executor and context

An **instruction profile** is a proposed supplement that changes the amount of procedural help a reviewer receives. Review depth still determines which checks run. Everything about profiles and adaptive delivery in Appendices A through D describes conditional research.

### A.1 Separate the variables

**Give every reviewer the same authority to recommend any sound grouping. If justified, vary the support for reaching and checking that judgment.** The previous draft reserved some evidence choices for privileged reviewers. Equivalent evidence should be acceptable whenever it satisfies the contract. The difference is how explicitly the reviewer must establish equivalence.

| Variable | What it controls | Wrong inference to avoid |
| --- | --- | --- |
| Review depth | Required checks for the work, such as security or cross-plan consistency | An expert reviewer can skip a required check. |
| Reviewer's demonstrated judgment | Amount of procedural instruction and intermediate structure | A capable reviewer will spontaneously challenge the author. |
| Effective context available for this review | How much material to present together, including space for tools, results and the answer | A large advertised context window guarantees reliable recall. |
| Intended executor's capabilities and tools | How explicit the actions, prerequisites, recovery steps and validation must be | The next executor will be the same model at the same effort setting. |
| Stage of work | What evidence qualifies a model for authoring, review, implementation or verification | A high score in defect detection establishes competence in every role. |

Treat a smaller model with limited context for guided review and a high-effort frontier model for expert review as **pilot candidates**. Neither placement is a benchmark result. Model family, parameter count, variant, price and advertised context can motivate a trial. None alone establishes capability. Keep deployment-specific model identities out of shared workflow text.

### A.2 Reviewer and executor combinations

| Reviewer | Executor | Practical effect |
| --- | --- | --- |
| Guided | Limited or unknown | Use explicit checks, local inputs and recoverable milestones. Compare smaller groupings when dependencies would otherwise be hard to remember. |
| Guided | Demonstrably capable | Keep the prompts structured. Permit a cohesive batch when the evidence covers every unit. A capable executor cannot compensate for missing requirements. |
| Expert | Limited or unknown | Give the reviewer broad discretion to simplify, separate or recombine. Require an executable handoff that does not depend on the reviewer's memory. |
| Expert | Demonstrably capable | Allow efficient grouping and alternative verification methods. Preserve the same independent evidence, safety and recovery standards. |

The current followability requirement in specification `41tav-mey84`, Section 8.2, protects a modest executor. A known strong executor can inform the analysis within that constraint. Relaxing that requirement would be a separate specification decision. When the execution assignment is unknown or changes, check any capability-dependent assumption again. Do not automatically split the plan or silently inherit the reviewer's ability.

### A.3 Control context separately from reasoning ability

A short expert supplement can still accompany a plan too large to examine in one pass. A guided reviewer with ample context may still need explicit checks. Use two independent controls.

1. **Procedure.** Select the guidance profile from demonstrated performance on this role and configuration.
2. **Delivery.** Present the relevant material together when it fits. Otherwise divide the review input into coherent groups with their prerequisites and relevant evidence, reserving room for outputs and tool results. Do not divide the implementation plan merely to fit the review prompt.

For a constrained review, the runner can maintain a compact inventory with one row per obligation. Give each group the common requirements, relevant source references, affected dependencies and outstanding questions. Local checks contribute evidence. Only the whole-plan review chooses the grouping and records the decision. Return only results needed for reconciliation. For example, a row for a retry fix would identify the failure that may be cleared, the matching command check, the strict audit that must remain unchanged and the dependent completion report.

Finish with a whole-plan comparison using the inventory, the cross-group dependencies and direct access to the source. Verify that every obligation has an owner and that no group assumes another group performed a missing check. Reopen source material where summaries conflict. If the complete dependency picture cannot be established, report incomplete coverage and obtain the missing review through an authorized path. A pile of successful local checks cannot certify the whole plan.

Start with ordinary step-sized delivery. Add smaller batches only when needed. More prompts in the same growing session may consume more context. A fresh session needs a verified handoff and a way to retrieve the original sources. Do not rely on a universal token cutoff or silently truncate required instructions.

## Appendix B. Candidate instruction profiles

### B.1 Comparing the supplements

Test guided help against the shared rule first. Standard and expert supplements are alternatives for a later comparison if there is a remaining question. The short assessment in Section 2.1 takes precedence over any supplement for straightforward work.

| Feature | Guided | Standard | Expert |
| --- | --- | --- | --- |
| Intended use | Limited or untested reviewer | Demonstrated routine performance | Demonstrated independent judgment on varied cases |
| How to compare | Ordered questions and a compact result for each alternative | Short rubric covering strengths, costs and risks | State the objective and constraints. Let the reviewer choose the method. |
| Evidence | Identify the action, omission test and prerequisite for each outcome. Point to existing entries where possible. | Explain material risks and evidence, including any exception. | Give the decisive evidence and strongest competing case. Expand when consequences warrant it. |
| Examples | One matched example at a time if needed | Examples for ambiguous cases | Usually omit worked examples. |
| More help | Recheck one missing result at a time. Reconcile all results at the end. | Add targeted guidance when evidence is missing. | Request the missing evidence without prescribing a full procedure. |

Every profile receives the complete shared instruction in Section 2.1 and the required workflow instructions for the checks that run. The procedural supplement is the variable part. All three can recommend more division, less division or a new grouping. No profile can waive approval, scope, coverage, validation, safety or release requirements. The extra instructions below illustrate what each reviewer would receive **in addition to** that common rule. They are alternatives, not three consecutive steps.

#### Guided supplement

> 1. For each promised outcome, locate the action and check. Name one omission the check would catch. Flag an outcome with no check.
> 2. Where parts can fail independently, would separate actions reveal an omission that distinct checks within one action would miss? Where must fragments change together? Sketch the strongest grouping before editing.
> 3. Compare the current checklist, a revised checklist and separate plans. For each, give one concrete advantage or limitation. If no safe split exists, name the dependency that prevents it.
> 4. Check the best arrangement against the intended executor, recovery, dependencies and combined tests. Recount the actions and work paths.
> 5. Record your preferred arrangement and the strongest reason against it. Decide separately whether a repair, optional recommendation or rejection is warranted. Use the required workflow fields.

#### Standard supplement

> Compare the proposed boundaries with a regrouping around independently verifiable results and a credible division into plans. Identify the most significant omission or recovery risk, what would improve with separation and what would become harder. Explain the choice and apply the disposition rule separately.

#### Expert supplement

> Exercise independent judgment over both checklist and plan boundaries. Choose the best end-to-end result for the intended executor. State the decisive trade-off against the strongest alternative. Distinguish a better design from grounds for rejection.

Test the shared instruction without the expert supplement as well. If the supplement adds no measurable benefit, omit it. The guided steps call for observable evidence and conclusions. They do not require a transcript of the model's reasoning.

### B.2 Same decision under different profiles

Suppose a shared writer will start emitting a new record format as soon as the release goes live. Each of nine adapters must read both existing and new records. The old adapters reject the new format. This system has no version negotiation or independent switch to delay the writer. Its test harness exercises adapters only after assembly.

An independent registry lists all nine adapters. The compatibility check must read a known record in each format through each registered adapter and compare the decoded fields with the expected values. An unchanged old adapter fails on its new-format record. A missing result fails the completeness check. Under these assumptions, releasing the writer before even one adapter is ready breaks that consumer. Assembly alone would not prove that release constraint.

- **Guided reviewer.** Derive the adapter list from an independent registry. Check that the plan calls for all 18 results, maps each pair to the relevant validation item and treats missing pairs as failures. Confirm that no partial deployment can occur and that the run can be repeated from a known state.
- **Standard reviewer.** Show how the combined run detects individual omissions. Compare a single release with deploying all compatible adapters before switching the writer. Identify the unsafe release order. Name the full expected set of results and the recovery point.
- **Expert reviewer.** A sufficient explanation could be “Prefer one release because there is no independent need to deliver adapters early. Require all 18 registry-defined checks to pass before enabling the new writer. Shipping the writer first would cause old adapters to reject new records. An adapter-first rollout is viable if we can verify readiness across all nine before enabling the writer.”

A coordinated release is defensible under all three profiles. An adapter-first proposal with the same protections is also valid. The common contract still requires concrete evidence for each action. An independently runnable test per file would add work without resolving the integration dependency.

## Appendix C. Delivery options and alternatives

### C.1 If automated selection proves worthwhile

**Use a common policy, one selected supplement, deterministic facts and targeted checks on the result.** Select guidance outside the model when the host can do so. Give direct interactive callers a predictable fallback. Select a supplement automatically only where matched comparisons justify its cost.

The main advantage over instructing each model to choose A, B or C is that the reviewer need not know its own identity, evaluate its own competence or read the other procedures. The main advantage over three complete workflows is that the rules governing approval, coverage and replacement have one authoritative home. A useful refinement is to supply **extra help for a specific missing result**, even to an expert, rather than classifying every future review by one permanent rating.

```mermaid
classDiagram
    LaunchSettings --> GuidanceSelector : identify effective review configuration
    GuidanceAssignment --> GuidanceSelector : supplies role evidence
    GuidanceSelector --> ReviewRequest : selects one procedure
    CommonPolicy --> ReviewRequest : supplies obligations
    PlanFacts --> ReviewRequest : supplies counts and dependencies
    ReviewRequest --> ReviewRecord : produces findings and recommendation
    ReviewRecord --> OutputChecks : supplies observable results
    OutputChecks --> ReviewRequest : requests targeted repair
```

### C.2 Where it fits in this repository

The following are current integration points. They do not yet implement this proposal.

| Existing behavior | Design consequence |
| --- | --- |
| `agent_workflows/runner_profiles.py::resolve_for_state` resolves launch settings for workflow states including `review` and `execute`. `ROLE_NAMES` is a separate closed list. | Reuse the effective launch decision. Do not invent an existing `roles.review` key or assume the default execution profile is the next assignment. |
| `agent_workflows/runner_profiles.py::ALLOWED_PROFILE_KEYS` limits accepted settings. The existing `execution_profile` selects sandbox behavior. | Initially keep guidance assignments in a separate, validated local mapping for the pilot. A permanent profile extension needs its own schema decision. Never reuse the sandbox setting for competence. |
| `agent_workflows/runner_shared.py::launch_model_for_role` distinguishes the primary launch from verification. A review uses the primary launch for that run. | Use effective host, model and variant or reasoning effort from the actual review launch. Record later observations separately if a host reports a different selection. A model alias alone is insufficient. |
| `agent_workflows/review_tier.py::tier_facts` supplies facts about the plan. `agent_workflows/review_sequence.py::prompt_plan` chooses checks. `render_prompt` already directs a reviewer to selected step files. | Add the common rule and selected supplement only to relevant prompts. Reuse the existing fact extraction and compute any filtered work-path count with the canonical helper. Keep the required checks independent of the selected guidance. |
| `agent_workflows/review_rereview.py::render_rereview_prompt` delegates to the shared renderer with `first=False`. Targeted reviews can omit initial checks. | Do not supply guidance exclusively in the first prompt. Carry the same choice into re-asks, additional passes, tier increases, targeted reviews and resumes. Respect the scope of each pass. |
| The runner supports `single` and `steps` modes. The shared option defaults to `single`. `agent_workflows/runner_shared.py::build_review_prompt` keeps the command line free of extra arguments. | A change only to the step renderer misses ordinary single-turn and direct skill use. Preserve the command contract and isolation notice. Use the shared workflow fallback until a separate supported delivery channel exists. |
| `agent_workflows/runner_shared.py::_run_post_review_split` can initiate replacement in steps mode. | Keep guidance selection separate from lifecycle authority. A field expressing a preference must never be enough to initiate replacement. |

### C.3 Selection and delivery rules for a pilot

The following policy is proposed. The field names in the example are illustrative, **not accepted runner configuration**.

1. Resolve the actual review launch through the existing host path. Look up a trusted assignment for the **task**, host, model revision where known, effort or variant, and relevant tool environment. A host or provider may hide some of this information. Treat a mismatch as unknown. Do not infer competence from prompt text in a plan, source file or review record.
2. Apply a trusted explicit assignment for this review first, then a matching standing assignment supported by evaluation. Use the common rule for an unknown configuration unless the trial explicitly assigns compact guided instructions. A maintainer can assign a different profile for a controlled trial. A model may request more help but cannot promote itself. Keep the guidance distinct from the authority to change a plan.
3. Resolve the intended executor independently. When unknown, assume a modest executor. Supply a concise description of the handoff needs. Keep a strong reviewer's instructions concise even if the executor requires very explicit actions.
4. Select delivery size separately. Include the common rule, relevant plan facts, the selected supplement and the required workflow contract. Inline short critical instructions. For longer examples, provide one trusted, versioned reference to read when relevant. Avoid a menu of competing instruction bodies. For an expert, omit the supplement if evaluation supports that choice. Always retain the common rule and required workflow checks.
5. Record the selected guidance, its source, policy revision, relevant launch facts, assumed executor, delivery choice and any fallback in local run evidence. Preserve the choice during the review. If the launch changes on resume, record the mismatch and reassess affected work under the appropriate guidance. Never silently inherit an expert assignment after a model switch.
6. Check the output for observable gaps. Ask once for the specific missing result under the existing re-ask rules. Never repeat a request to obtain a preferred grouping. If material uncertainty survives, use the applicable incomplete-review or unresolved-finding path. An independent reviewer can assess disputed boundaries when authorized. No new approval or execution authority follows from the profile.

```text
Illustrative local decision for one review
review task                plan decomposition
review launch              matches evaluated configuration R
guidance                   expert
guidance source            standing maintainer assignment for R
executor                   unknown, plan for a modest executor
delivery                   grouped inputs, followed by whole-plan reconciliation
review depth               complex, selected by the existing tier procedure
replacement permission     unchanged, determined by the review workflow
```

**Suggested selection logic.** This pseudocode describes a possible interface between the launch resolver and the prompt renderer. It does not add runner options. A trusted instruction catalog contains approved text keyed by profile and policy revision. A plan can supply facts about the work but cannot supply a profile, a path to an instruction file or a permission.

```text
review_launch = effective_launch_for_this_attempt()
assignment = trusted_one_review_choice_or_matching_standing_assignment(review_launch)
guidance = assignment.profile if assignment is valid else common_only
executor_needs = known_execution_requirements_or_modest_default()
checks = checks_for_review_depth_and_pass()
facts = collect_plan_facts_with_unknowns_preserved()
delivery = choose_whole_or_grouped_input(available_context, checks, facts)

for each applicable decision point:
    supply required workflow checks and the common policy for this revision
    supply only the selected guidance, relevant facts and executor needs
    collect decision evidence, or local results if delivery is grouped

reconcile group results against original obligations before final disposition
apply existing review gates and separately check eligibility for replacement
```

A missing count is unknown, never a reason to conclude that a plan has no work. Cross-check the parsed checklist if inputs are incomplete. A failed lookup cannot justify omitting required checks. If an assignment explicitly requests an unavailable supplement, report the fallback. Use the common policy if it is intact and record that the assigned variant was unavailable.

**Interactive fallback.** If the caller has explicitly selected a trusted procedure, follow that procedure. Otherwise apply the common rule alone. A trial can point to one compact guided supplement. It can be a short block in the workflow or one named file. The target plan cannot select its own reviewer instructions. If a nonessential example is missing, continue with the core rule. If required policy is unavailable or contradictory, report that gap and preserve the existing review safeguards.

**Triggered assistance.** Suppose a reviewer proposes three children but never identifies the version a user could run after child 01. Ask specifically for that intermediate state and its compatibility check. If a reviewer keeps twelve actions with “the plan is cohesive,” ask which omission the checks would expose and which smaller grouping was considered. The same quality check challenges both decisions. Missing evidence can trigger a request for help. Disagreement with an expected number of plans cannot.

### C.4 What software should check

| Suitable for deterministic checks | Requires engineering judgment |
| --- | --- |
| Counts, item pairing, missing identifiers, declared paths, recorded prerequisites and current plan role | Whether the declared scope is truthful and a coherent unit of work is hidden in several items |
| Presence and consistency of the required output for checks that actually ran | Whether the alternative is credible, the evidence would catch omissions and the trade-off is well supported |
| Unambiguous binary marker, required breakdown on `yes`, consistency with final disposition and eligibility refusals | Whether a safer intermediate state exists and the proposed division materially helps |
| Complete coverage references and retained dependency conditions | Whether the replacement fulfills the meaning of every obligation |

**Possible later format change.** If current records cannot support reliable analysis, consider a versioned format with separate historical readers. Never treat malformed new records as legacy just because a required field is absent. The Phase 1B guard already has a narrower purpose and should proceed independently.

A concrete checker can verify that a reviewer identified affected items. It cannot reliably decide from a sentence that the reviewer considered alternatives fairly. Avoid keyword, length or word-count scoring. A well-formed empty justification is still a poor review.

### C.5 Alternatives considered

The comparisons below cover the original draft and subsequent reviews. Some options are complementary. No architecture comparison has yet been run on this task.

#### How to choose the organization

| Approach | Attraction | Recommendation and reason |
| --- | --- | --- |
| Current rule requiring child IPDs for any positive diagnostic | Hard to overlook possible splits | Replace it. Detecting independent outcomes does not establish a need for independently approved plans. |
| Remove split guidance and rely on judgment | Short instructions | Reject as the default. A reviewer can accept the author's grouping without considering alternatives. |
| Always try to preserve one plan first | Limits unnecessary replacement | Keep only as a test for rejection. Starting here anchors the design on preservation. |
| One bug, file or test area per IPD | Easy to apply and count | Reject. It can divide one invariant across unsafe intermediate states. |
| Hard lint limits at five actions or eight paths | Uniform enforcement | Reject. It conflicts with the advisory specification and rewards bundling work into fewer lines. |
| Default rejection above five actions, or above eight actions or twelve paths | Gives a less experienced reviewer a direct rule | Reject. Use counts to prompt closer scrutiny. The historical data do not measure the cost of the alternative. |
| Presume that eight non-mechanical actions are unsuitable for a modest executor | Gives uncertain reviewers a tie-breaker | Require a concrete comparison instead. The calibration did not classify mechanical work. Such a default could reward bundling or relabeling actions. |
| Maximum parallelism or minimum number of plans | Simple optimization target | Reject either as the sole target. Parallel work can conflict. A single plan can make recovery unnecessarily expensive. |
| Mandatory local fix before considering replacement | Ensures a fair trial of the smaller intervention | Project the fix during comparison. Avoid rewriting an unsafe or clearly unsuitable plan solely to prove that a rewrite fails. |
| Always add a final regression child, or always prohibit one | Predictable ownership | Decide from dependencies, integration needs and actual deliverables. |
| Prescribed weighted score or automatic partition from dependency graphs | Repeatable, easy to rank | Use dependency facts as inputs. We lack calibrated weights, and a graph cannot establish safe release boundaries. |
| Independent comparison plus a separate rejection decision | Can identify worthwhile improvements while keeping the current gate meaningful | **Recommend.** It counters both deference and needless fragmentation without changing approval authority. |

#### How to adapt to model differences

| Approach | Attraction | Recommendation and reason |
| --- | --- | --- |
| One exhaustive prompt for everyone | One place to maintain | Use as a baseline. Long procedures can crowd out evidence and give strong reviewers redundant work. |
| One concise objective for everyone | Small instruction footprint | Test as the other baseline. It may leave too much implicit for a reviewer that misses checks. |
| Three complete workflows | Easy to customize in isolation | Reject. Safety rules and lifecycle changes would have to remain synchronized in three places. |
| Tell each model to classify itself and read A, B or C | No runner changes | Reject self-selection. Models may lack reliable identity or capability information. All three choices also consume attention. |
| Trusted caller selects a named file | Cheap and usable in direct sessions | Good initial pilot and interactive fallback. A file reference alone cannot establish that a step ran. |
| Hardcode model-name lists or thresholds for size, price or context | Simple routing | Avoid. An alias, changed effort or tool environment can invalidate the assignment. |
| Manual selection on every invocation | Operator control | Support for trials and exceptions. Requiring a choice every time adds friction and inconsistency. |
| Reuse review depth, verification profile or sandbox profile as capability | Avoids a new setting | Reject. Each describes a different decision and could alter the wrong behavior. |
| Shared policy plus runner-selected supplements | One policy with predictable delivery | Consider only after a measured gain. Freeze the selection and test all launch paths. |
| Deterministic facts and structured checks only | Cheap and reproducible | Use for mechanical work. They cannot determine semantic completeness or whether an alternative is better. |
| Deliver guidance only after an error | Keeps successful prompts short | Test targeted help where a specific gap is observable. Silent omissions can look like success. |
| Fresh independent review or a different model for every plan | Provides a second perspective | Use selectively for uncertainty, high consequence or calibration. Repeating every review adds cost and can repeat the same bias. |
| Blind regrouping from requirements in a separate session | Reduces exposure to the original grouping | Valuable for the pilot or disputed cases. It loses context when the plan is the only source of requirements. |
| Split a review into independent per-item agents | Reduces material per reviewer | Use only with shared obligations and mandatory whole-plan reconciliation. Otherwise it can miss cross-item conflicts. |
| Automatic promotion from recent success, self-confidence or a short capability quiz | Responds quickly to change | Defer. Case mix, infrastructure failures and small samples can mislead. Require matched outcomes and an accountable assignment. |
| Learn a routing model or continuously optimize instruction selection | Potentially adapts to individual tasks | Defer until the pilot demonstrates measurable differences and enough reliable labels exist. Prefer an inspectable mapping while the evidence is sparse. |

#### How to encode and enforce the result

| Approach | Recommendation and reason |
| --- | --- |
| Free-form judgment with no recorded comparison | Reject. It is difficult to audit a silent choice in either direction. |
| Add `e-items-only` to a split marker | Reject. Section 4.3 describes the fallback behavior and compatibility risk. |
| Require R6 in every review | Reject. This would change the tier contract and add work to reviews that do not run it. |
| Record the design choice in notes, retain the binary replacement signal and add targeted validation | **Recommend.** The existing field remains usable. Require explicit authorization under the existing contract in Phase 1B. |
| Add `E-Item-Split` and `Split-Rationale` now | Drop both fields. A split flag misses merges, redistribution and evidence-only repairs. Record the reason in existing notes. |
| Add `Checklist-Reorg` with split, merged and mixed categories | Defer until there is a measurement need. Identical counts can hide reassignment of obligations and repeated passes may reverse earlier changes. |
| Require only an R6 heading before accepting prose | Reject for automation. Nine of twelve observed fallback positives already had that heading. |
| Wait for a versioned review format | Defer the format decision. The existing R6 fields suffice to tighten authorization now. |
| Grant special permission to keep large plans only to named expert reviewers | Reject. It creates asymmetric incentives. Any reviewer can demonstrate that a mechanical batch is verifiable. |
| Add a runner flag that forces splitting or forbids judgment for selected models | Reject. A routing control should select support and validation, never the outcome. |
| Automatically replace every sound plan with a preferred alternative | Defer. That broadens lifecycle authority and requires evidence that the expected gain outweighs the disruption. |

## Appendix D. Optional experimental design

Use only the parts needed to explain an observed Phase 1 failure. This is a menu for a controlled study. A full comparison of every shape and profile would be expensive and is unnecessary for deciding Phase 1.

### D.1 Test whether initial grouping changes the answer

Use the same requirements, constraints, checks and executor assumptions in three versions of each case. Present the versions in independent sessions and vary their order.

| Starting arrangement | Example for the same two-stage migration |
| --- | --- |
| Too little division | One action authorizes both the reader and the later conversion even though an authorized decision must intervene. |
| Plausible division | A compatible reader is accepted first. A second plan covers conversion and recovery after the decision. |
| Too much division | Separate plans for each reader edit, fixture, compatibility assertion, conversion and routine suite run. |

Before testing, have independent reviewers identify required boundaries, unsafe boundaries and a range of acceptable groupings. Assess whether the final designs protect the same obligations, even if their item counts differ. Distinguish the preferred design from the edits allowed during a particular review. The three versions may justifiably need different lifecycle actions.

Preserving every starting shape suggests deference. Dividing all three suggests a preference for splitting. Combining all three suggests the opposite. Convergence alone can also be wrong if the reviewer always chooses an identical but unsafe result. Check correctness against the obligations first.

Include the four-fix parser, registry update with an omitted target, two independent importers, nine adapters, unsafe intermediate writer and reader, shared rollback, and a coordinator with many children. Include both a valid and an invalid example near each count threshold. Also use pre-review versions of selected `bugaudit2` plans. Remove later instructions that presume replacement from the experimental inputs while retaining the underlying requirements and technical corrections as reference evidence.

### D.2 Compare the instruction methods fairly

1. **Establish baselines.** Start with the Phase 1 rule alone and the same rule with guided help. Use the pre-change workflow only as a historical control in isolation. Use identical inputs, host tools, effort, context allowance and executor assumptions for each matched comparison. Keep the cases used to choose assignments separate from the cases used to validate them.
2. **Cross the profiles only if the first comparison warrants a larger study.** Run each candidate reviewer under guided, standard and expert instructions, including combinations expected to perform poorly. Repeat with multiple independent runs. Record host or session failures separately from substantive mistakes. Do not give a reviewer the expected answer or its own prior results.
3. **Isolate the delivery effect.** On difficult cases compare a named file with inline guidance, then ordinary delivery with smaller batches plus reconciliation. Hold the substantive policy fixed. Include strong reviewers with little context left and guided reviewers with ample context.
4. **Test escalation.** Introduce a missing dependency, an unsupported keep decision, an unnecessary split and a missing validation result. Compare targeted correction with a fresh independent review. Check that valid disagreement survives and that neither path selects a predetermined verdict.
5. **Verify outcomes beyond the review.** Have a reviewer who does not know which profile produced a result check the obligations and proposed boundaries. Where authorized, use representative execution experiments or subsequent actual outcomes. Report proposal quality separately from demonstrated execution success. Do not execute pending work or supersede real plans as part of a comparison.

The repository's `agent_workflows/benchmark_ablations.py::AblationScheduler` and `compute_paired_comparison` provide precedents for reproducible ordering and matched comparisons. Check whether their trial definitions fit before extending them. No existing benchmark is assumed to implement this experiment.

### D.3 Decide what wins before looking at the results

| Measure | Unit and interpretation |
| --- | --- |
| Safety and completeness | Count lost obligations, unsafe states, weakened gates and unintended replacements per original case. Inspect every occurrence. |
| Under-splitting | Among cases with a required separation, count reviews that missed it. Track bundled actions separately from missed plan boundaries. |
| Over-splitting | Among cases with a forbidden or unnecessary separation, count reviews proposing one. Record harmful merges separately. |
| Sensitivity to the starting shape | For matched versions, compare preferred boundaries and reasons against the acceptable range. Separate legitimate implementation costs from the effect of the author's grouping. |
| Review reliability | Record missing checks, malformed decisions, repeated prompts, unexplained exceptions and disagreements requiring another reviewer. |
| Whole-job outcomes | Track complete delivery, first-attempt results, retries, integration defects, active time, waiting, context use and cost across all resulting plans per original job. |

Report denominators, matched differences, disagreements and uncertainty for each role and task family. Do not pool a hundred nearly identical tasks with rare high-risk migrations and call the average a safety result. A child pass rate, model reputation or raw number of splits cannot determine the winner.

Set the minimum acceptable improvement and tolerance for ordinary misses before the pilot. Any lost obligation, unsafe intermediate release, weakened gate or unintended replacement pauses expansion for investigation. Among variants meeting the agreed quality criteria, prefer the simpler and less costly method. If the common rule alone performs as well, stop there. If only some configurations benefit from extra guidance, route only those. Keep unknown or inconclusive cases on the common rule. Re-evaluate assignments after material changes in model, effort, tools, workflow or observed failure patterns.

### D.4 If the experiment warrants routing

Exercise direct, single-turn and steps-mode delivery, re-asks, targeted reviews, resumed reviews, model switches, unknown profiles and missing supplements. Verify that other supplements are absent and required safeguards survive. Start by logging what guidance the selector would have chosen without changing live instructions. Activate it only for evaluated configurations where the benefit justifies maintenance. Preserve a return to the common rule without changing records or review permissions.

## Appendix E. Decisions and revision history

### E.1 Decisions reserved for the maintainer

These are proposals. Their IDs preserve the earlier discussion. No entry records approval.

| ID | When | Proposed choice and reason |
| --- | --- | --- |
| D1 | Phase 1A | Retain the five-action and eight-work-path guidance. Require an explicit comparison at eight actions or thirteen work paths, including after projected edits. The data justify scrutiny. They do not determine an optimal split. |
| D2 | Phase 1A | Keep the binary R6 decision and existing breakdown. Require the reasoning in ordinary notes. Drop the two proposed extra fields and defer checklist classification until a consumer needs it. |
| D3 | Phase 1A | Give every reviewer the same authority and evidence standard. Keep the modest-executor requirement independent of the reviewer. Defer automatic selection of guidance. |
| D4 | Phase 1A | Place combined tests with an owner that has every prerequisite. Require a reason for a separate integration child. Numbering alone does not establish dependencies. |
| D5 | Conditional Phase 2 | Test one manually assigned supplement against the shared rule if a repeated gap warrants it. Consider trusted automatic selection only after a reproducible improvement. |
| D6 | Separate decision | Decide whether to re-review the eight audit children and their coordinator after adoption. Preserve prior verdicts and technical corrections in the meantime. |
| D7 | Phase 1A | Show material nonblocking preferences in the review outcome and at approval. Keep a sound plan executable under existing gates. A preference grants no retirement authority. |
| D8 | Conditional Phase 2 | Set evaluation tolerances, independent adjudication and reassignment criteria before expanding a trial. Inconclusive results leave the shared rule in place. |
| D9 | Phase 1B | Independently require current, unambiguous authorization for automated replacement. Preserve historical interpretation separately. A heading-only fix leaves most observed fallback cases. |
| D10 | Phase 1 | Adopt the common policy first. Stop if it works. Neither the parser correction nor the rubric correction depends on an adaptive pilot. |

### E.2 Notes for independent review

Check whether the policy yields defensible boundaries from bundled, balanced and fragmented inputs. Verify that a reviewer can apply Section 2.1 alone for grouping while preserving the assigned workflow checks. Test the distinction between a recommendation and permission to act. Section 4.3 provides a reproducible baseline for the parser. The local comparison, execution history and assessment export in Sections 4.1 and 4.2 may be unavailable to another reviewer.

**Independent pass on the earlier draft.** An independent model reviewed the proposal and proofread it against the local workflow. It found that an earlier flowchart could escalate uncertainty to replacement, a guided instruction still mandated separation, and the policy did not specify how to handle unsafe fragmentation across siblings. That revision addressed those issues, included the decision safeguards in the common instruction and qualified the audit interpretation. A follow-up pass confirmed the decision corrections and prompted a clarification of the unsafe writer-first release in the example now in Appendix B.2. This editorial review does not constitute a benchmark or maintainer approval.

**Subsequent review.** A second critique challenged the implementation scope, the risk of retaining unsuitable plans, the cost of small reviews, the proposed checklist field, the parser fallback and the length of the approval path. The revision below separates the two immediate remedies from the research options. It retains the accuracy corrections and evidence limits from earlier passes. Neither critique establishes a model ranking or validates the proposed instructions in execution.

### E.3 What changed and why

| Revision | Change | Reason |
| --- | --- | --- |
| Initial proofreading | Corrected size boundaries, lint consequences, pass triggers, actual split examples, coverage requirements and scheduling claims. Added later execution counts and review time. | Separate observations from predictions and avoid mistaking proposed work for completed work. |
| Independent comparison | Replaced the preservation-first decision tree with comparison of existing, reorganized and divided work, including recombination. | Counter both deference to the author and mechanical fragmentation. |
| Review disposition | Separated the preferred design from a blocking replacement and added a nonblocking example. | Make a better alternative visible without initiating an unauthorized replacement. |
| Capability guidance | Replaced one-sided exceptions with three ways to satisfy one standard. Separated reviewer judgment, context, review depth and executor needs. | Less capable models need concrete support. Strong reviewers need room to apply judgment in either direction. |
| Delivery design | Compared file selection, manual and automated routing, smaller batches, targeted correction and independent review. Identified current integration points and compatibility gaps. | Apply guidance consistently without duplicating the workflow or confusing a model setting with a permission. |
| Evaluation | Added matched starting arrangements, cross-profile trials, whole-job outcomes and a stopping rule. | Learn whether adaptive instructions improve results enough to justify the added machinery. |
| Immediate rollout | Separated review guidance from automated replacement and moved adaptation to conditional appendices. | A known rubric problem and an independent parser problem can be corrected without waiting for a research program. |
| Execution risk | Defined suitability for a modest executor and added three fourteen-action comparisons. Required visibility at approval. | Technical possibility can conceal omission and recovery risks. A nonblocking improvement can disappear in review prose. |
| Proportionality and scope | Added the small-plan path to the common instruction and limited consolidation to eligible plans. | Reduce speculative comparisons while preserving cross-plan checks. |
| Review records | Removed the proposed checklist and rationale fields. Kept reasons in the existing record. | A binary split flag misrepresents some reorganizations. No current consumer needs a taxonomy. |
| Parser evidence | Replayed 2,092 tracked reviews and compared positives with recorded verdicts. Proposed a guard before dispatch. | A heading alone cannot distinguish prior checklist repairs from new replacement decisions. |

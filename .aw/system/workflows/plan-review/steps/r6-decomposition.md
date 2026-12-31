# Check R6: Decomposition and Splitting

Choose the best grouping of the work for the whole job, then decide separately whether the submitted plan requires bounded repair, a nonblocking recommendation, or replacement as a plan Set.

## Shared grouping rule

- **Preserve obligations, challenge boundaries:** Keep required outcomes, accepted decisions, safety constraints, and evidence obligations intact. Treat the author's checklist and plan boundaries as proposals unless an authorized decision explicitly mandates them; preserve a mandated boundary or raise the conflict for decision.
- **Fast path for tiny straightforward plans:** For one or two straightforward actions, one sentence explaining the grouping suffices when each action is focused, verification is clear, work stays within ordinary sizing guidance, and there is no material risk or sizing concern. Skip speculative alternatives. All other assigned review checks still apply.
- **Compare on the merits:** Otherwise, identify promised outcomes, independent failure cases, shared invariants, approvals, and recovery points from available evidence (using the plan itself when it is the only requirements source). Compare: (A) keeping the submitted grouping, (B) reorganizing `E-*` items inside one IPD (splitting bundled actions, combining fragments, strengthening evidence, or reordering), and (C) dividing into separate child IPDs with safe intermediate states. Consider consolidating plans only when all affected plans are eligible for this review; reading a sibling for consistency does not make it eligible for consolidation.
- **Two distinct tests:** An action boundary (`E-*`) is useful when a separate action and check expose an omission, clarify an outcome, or make retry manageable. A plan boundary (child IPD) is useful when independent execution, verification, recovery, authorization, or delivery materially improves the whole result. Place combined checks with an owner that holds every prerequisite; justify any separate integration child by a concrete deliverable or independent-branch need (order number alone establishes no dependency).
- **Modest-executor bar:** Choose the most reliable and efficient arrangement for the whole job. Assume a modest executor when the assignment is unknown, and ensure any plan remains followable by a modest executor (spec `41tav-mey84` Section 8.2).
- **Counts scale scrutiny, never force a split:** Aim for about 5 `E-*` items and 8 work `Scope-Paths` (excluding `.ipd.md` and `.spec.md`, per `agent_workflows/ipd_schema.py::countable_scope_paths`). Examine extra work at 6+ `E-*` items or 9+ work paths. At **8+ `E-*` items or 13+ work paths** (before or after projected edits), record both counts, compare a concrete alternative, and explain how the preferred grouping contains omission, coordination, and recovery risks (or name the constraint preventing a safe division). Investigate material risks and maintainer sizing concerns at any size.
- **Separate preference from rejection:**
  - Keep a sound plan executable when bounded in-place edits suffice, including splitting or merging `E-*` items (reconcile `V-*` items with `E-NEW` and `aw ipd sync`).
  - When multiple IPDs would be materially better but a repaired single plan remains sound, keep the plan executable, note the preferred boundary, benefit, cost, and reason in `### Step R6` and the gate review's `--findings-summary`, do not invent a finding or gate for a preference, and record `- Split-Recommended: no`.
  - Record `- Split-Recommended: yes` only when a material defect in execution would survive bounded repair within one plan **and** a specific safe division resolves it. Record `REPLAN` (recovery case `split`), verdict `REJECT - NEEDS REPLAN`, and readiness `no-go`.
  - Record `- Split-Recommended: no` for all other cases, including optional division, consolidation, uncertainty, and unrelated `no-go` verdicts. Never use split automation to merge plans.

## Recording `### Step R6` and automated replacement

- In the review record's `### Step R6` subsection, start with `- Checked: <what was examined>`, then write **exactly one** standalone `- Split-Recommended: yes` or `- Split-Recommended: no` line. Put the comparison rationale, any in-place splits or merges, verification updates, or optional split preference in ordinary bullet notes below it (do not add extra marker values such as `e-items-only`).
- Do not add standalone `AW-SPLIT:` shorthand lines. Use `- Split-Recommended: yes` or `- Split-Recommended: no` unambiguously.
- When `- Split-Recommended: yes`, include these breakdown fields in `### Step R6` so the automated split step can author the replacement Set:
  - `- Proposed-Set: <set-id>` (a new lowercase letter-first mnemonic Set id, 14 characters or fewer preferred, 24 characters maximum, distinct from the current Set and existing Sets)
  - `- Orchestrator-Scope: <summary of the Order 00 orchestrator scope>`
  - `- Child-Plans:` followed by one indented bullet per child plan describing its Order number, scope boundary, prerequisites, and whether it waits or can run independently
- Also record a corresponding current-round `### Findings` row with decision `REPLAN` tied to the decomposition/split recommendation.
- In steps mode, the runner calls `agent_workflows/review_split.py::authorize_post_review_split` before launching replacement authoring: replacement runs only when the current round has exactly one `### Step R6` section starting with `- Checked:`, exactly one standalone `- Split-Recommended: yes` line, a complete valid breakdown, a corresponding `REPLAN` finding, and a matching gate event recording `REJECT - NEEDS REPLAN` with `no-go`. Prose or `Findings` text alone never authorizes automated replacement.
- When authorized, the automated split step authors and validates the new Set, transfers `from_backlog`, `from_spec`, and `blocks_release`, rewrites dependent plans onto the new orchestrator, retires the original through `aw ipd set superseded`, and reports the new plans in `next_actions` without enqueuing them into the active run.
- Automatic splitting is refused for plans whose pre-review status was `approved` and for plans already created by a prior split (`split_from` set); in those cases, the `no-go` verdict and proposed breakdown remain for a human maintainer.

Record notes in the review record's `### Step R6` subsection starting with `- Checked: <what was examined>`.
Record findings per `_findings.md` in the current round's single `### Findings` table.

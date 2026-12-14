---
id: 89xag-dey90
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/89xag-dey90.jsonl; use `aw show 89xag-dey90`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Problem

Not every `REJECT - NEEDS REPLAN` review calls for an R6 size split. The existing automatic split is limited to a specific steps-mode outcome and refuses previously approved and split-born plans. The drain workflow tells agents to revise and re-review, but it does not distinguish bounded revision from redesign, replacement, decomposition, or deliberate abandonment. Findings `78vew-rik42` describe current checks and the inaccessible example records.

## Outcome

Design a safe recovery procedure for rejected plans outside the existing automatic split. Decide which cases can be revised in place and re-reviewed, when to write replacement plans or a Set, and who may abandon or change scope. Record decision points, observable exit conditions, and concrete operator guidance. Do not treat a readiness recheck, a backward status move, or `aw graduation` as proof that a rejected design was repaired.

For replacement, account for the original review findings and open questions, source backlog and specifications, requirements coverage and intentional exclusions, overlap with other work, release gates, old and new carrier links, prerequisites, downstream dependents, rollback, and final closure. Preserve the old review as history. Require a new review and applicable approval before execution. Backlog `27nik-res48` separately owns the verified automatic split coverage defect; do not duplicate its fix.

## Acceptance

- The chosen procedure explains how an operator identifies the review, reasons, and safe next action for bounded revision, redesign, split, blocked work, and abandonment.
- It states how missing or uncertain coverage and human-owned scope decisions are handled without silently retiring or closing work.
- Behavioral tests or a documented exercise demonstrate that linked release-blocking work remains traceable and cannot close merely because the rejected original was superseded.
- Guidance distinguishes implemented behavior from proposed behavior and reports when the affected repository or records are unavailable.

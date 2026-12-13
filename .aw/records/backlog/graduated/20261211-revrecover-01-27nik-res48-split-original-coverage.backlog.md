---
id: 27nik-res48
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/27nik-res48.jsonl; use `aw show 27nik-res48`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Problem

The automatic plan split can retire the original without checking that its replacement plans retain its obligations. Findings `78vew-rik42` reproduce this with a temporary repository: the original requires an export feature, no replacement mentions it, and `review_split.validate_split_set` returns valid. The orchestrator coverage gate checks the new orchestrator against its children, not the original against the replacement Set. Specification `34var-nim29` Section 10 requires valid new plans and graph transfer but does not specify an original-to-replacement coverage check. The split prerequisite check also compares targets rather than the full edge condition and requires only one child to carry each original prerequisite; it does not establish which children need it.

## Outcome

Design and implement a check before automatic retirement that accounts for the original plan's obligations and any deliberate scope changes. It must not silently treat missing, incomplete, stale, or unavailable coverage evidence as proof of coverage. Preserve the original and its links if the required check cannot establish the agreed coverage. Preserve the existing approval, dependency, rollback, and release-gate protections.

Choose and document who judges semantic coverage, how evidence maps original obligations to replacements or authorized deferrals, and how the runner handles uncertain or unavailable judgments. Consider cost and human intervention. Amend `34var-nim29` if the agreed behavior changes its contract. Coordinate with pending plan `54rus-hug83`, which changes split retirement policy but does not cover this comparison.

## Acceptance

- Behavioral tests demonstrate that an omitted original obligation cannot cause silent retirement, while an adequately covered replacement can proceed under the chosen policy.
- Tests cover incomplete or unavailable evidence, rollback, provenance, dependencies, release gates, and approved and split-born refusal cases.
- Dependency tests cover an edge with the same target but a weaker condition, and multiple children where more than one needs the original prerequisite. The design states how each affected child retains the required condition.
- Evidence identifies how reviewers verify semantic coverage and any intentional scope change; structural lint and new-orchestrator coverage alone are not presented as proof.

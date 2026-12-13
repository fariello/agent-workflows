---
id: 98reg-neb32
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/98reg-neb32.jsonl; use `aw show 98reg-neb32`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Problem

Executed plan `79soz-mad25` requires `aw check` to pass cleanly in V-04. Its recorded evidence instead lists four naming errors and six dangling-graduation errors in the baseline, plus scope drift during execution, and V-04 is marked pass. The record does not establish a clean check. The reason for the discrepancy is unknown. Preserve the executed plan and its evidence.

## Outcome and acceptance

- Run `aw check` on a suitable combined revision and record its actual output and exit code. Identify any remaining findings and their carriers; do not call a nonzero result a pass.
- Investigate how V-04 was finalized from the recorded evidence. If a defect is established, repair it with behavioral regression tests without weakening validation or changing historical execution records.
- Coordinate with validation-gap plan `41cas-tex81` and backlog `41yat-gen18`. Preserve the next-release gate until the gap is addressed. Do not claim specification `76yeh-wib20` is complete from the targeted tests alone.

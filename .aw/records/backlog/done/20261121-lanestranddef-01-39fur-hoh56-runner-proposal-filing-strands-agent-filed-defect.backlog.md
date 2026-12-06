---
id: 39fur-hoh56
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/39fur-hoh56.jsonl; use `aw show 39fur-hoh56`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

runner proposal filing strands agent-filed defect backlog items on unmerged preserved lanes

## Problem

The driver prompt instructs an executing agent to file a backlog item with `aw backlog new --apply` for each defect finding. When the agent commits those defect backlog items on its isolated lane branch and stops with a `proposal` (`fail-gate`), `agent_workflows/runner_shared.py::perform_coordinator_proposal_file` commits the proposal record directly onto `main` while the driver preserves the lane branch unmerged. The defect backlog items stay stranded on the unmerged lane branch, so the proposal record on `main` cites dangling backlog IDs that do not exist on `main`.

```mermaid
flowchart TD
    A[Agent files defect backlog items in lane] --> B[Agent returns blocked outcome with proposal]
    B --> C{Driver handles fail-gate proposal}
    C -->|Coordinator worktree| D[Proposal record lands on main]
    C -->|Lane preserved unmerged| E[Defect backlog items stay stranded on lane branch]
```

## Observed evidence

In `run-20261121T014040Z-2638602`, IPD `12puh-nes79` committed four defect backlog items (`90yuy-geg86`, `97hup-yov24`, `89fim-yod92`, `48rur-niz61`) on `aw/lane/12puh-nes79` and returned a material `tool-defect` proposal. The driver filed proposal `91tah-zon81` on `main`, referencing `90yuy-geg86` and `97hup-yov24`, while all four defect backlog files stayed unmerged on `aw/lane/12puh-nes79`.

## Fix direction

1. When `agent_workflows/runner_shared.py` files a `fail-gate` proposal or preserves a blocked lane whose `defect_report` reports findings, detect newly added backlog files under `.aw/records/backlog/open/` (and `.agents/backlog/open/` in legacy layouts) on the lane branch relative to its base commit.
2. Validate those newly added backlog files and land them onto `main` inside the coordinator worktree under the repository integration lock, without merging incomplete code or test changes from the preserved lane. Record an explicit refusal event if any lane backlog file fails validation.
3. Add a behavioral test verifying that when an isolated lane commits a defect backlog item alongside a failing test edit and emits a material proposal, both the proposal record and the defect backlog item land on `main` while the incomplete test edit remains preserved on the lane branch.

---
id: 57fag-maf48
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/57fag-maf48.jsonl; use `aw show 57fag-maf48`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

perform_coordinator_proposal_file truncates proposal summaries mid-word at 24 characters

## Problem

`agent_workflows/runner_shared.py::perform_coordinator_proposal_file` builds the filed proposal summary and IPD title by slicing `proposed_change` at 24 characters (`[:24]`) without stopping at a word boundary. By contrast, `_write_fallback_record` in the same function uses a 60-character budget (`[:60]`).

## Observed evidence

In `run-20261121T014040Z-2638602`, proposal `91tah-zon81` from IPD `12puh-nes79` received `- Summary: Proposal from 12puh-nes79: Create and execute a sco` and filename slug `proposal-from-12puh-nes79-create-and-execute-a-sco`.

## Fix direction

1. Update `agent_workflows/runner_shared.py::perform_coordinator_proposal_file` to use a word-boundary truncation helper with a budget consistent with `_write_fallback_record` so filed proposal summaries and slugs do not split words mid-token.
2. Add a behavioral test verifying that a multi-word `proposed_change` longer than 24 characters produces a filed proposal summary and slug that end on a complete word.

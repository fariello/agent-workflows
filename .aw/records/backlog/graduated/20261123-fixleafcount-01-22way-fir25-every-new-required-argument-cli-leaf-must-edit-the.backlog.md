---
id: 22way-fir25
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/22way-fir25.jsonl; use `aw show 22way-fir25`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

Every new required-argument CLI leaf must edit the hardcoded REQUIRED_LEAVES count in tests/test_usage_refusal_agent_record.py, which plans never list in Scope-Paths (hit by 20jez-pep11, 77zot-vet48, 76wad-sax64)

## Problem

`tests/test_usage_refusal_agent_record.py::test_exclusion_set_size_and_members` asserts a hardcoded count of parser leaves that take a required argument (`assert len(REQUIRED_LEAVES) == 72`). The parametrized test beside it already checks every such leaf's agent and JSON refusal behavior. The count adds only one thing: any plan that adds a required-argument leaf fails the core tier unless it also edits this file. Plans rarely list the file in `- Scope-Paths:`, so the edit shows up as `check.scope-drift` and needs a `--scope-reason`, or it lands on `main` as a failing test.

Observed three times:

- `20jez-pep11` (`describe`, count 69 -> 70)
- `77zot-vet48` (`meta repair`, count 69 -> 70; it reached `main` failing, see backlog `86qob-nim46`)
- `76wad-sax64` (`reviews record` and `walkthrough new`, count 70 -> 72; justified with `--scope-reason`)

## Expected behavior

Choose one:

1. Drop the exact-count assertion. The per-leaf parametrized test already covers each leaf's behavior.
2. Keep the count visible, but derive the expected value from `command_surface` declarations rather than a literal.

Either way, adding a required-argument leaf should no longer need an out-of-scope test edit.

## Discovery context

Found while executing IPD `76wad-sax64` (run `run-20261123T035302Z-2681364`). The first conformance run failed with `assert 72 == 70`.

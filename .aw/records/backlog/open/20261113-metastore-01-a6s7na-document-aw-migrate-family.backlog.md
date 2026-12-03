---
id: a6s7na
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/a6s7na.jsonl; use `aw show a6s7na`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

Document the aw migrate command family for users (carrier for 1vfqdu OQ-08 and ya4ee4 OQ-05)

## Scope

User documentation (README and reference docs) for `aw migrate`, `aw migrate layout`, bare `aw migrate`, `aw install --migrate`, and `aw migrate metadata` with its `--describe-host`, `--describe-model`, `--describe-limit` and `--no-describe` options. No metastore plan carries it today; `90iqr1` and its split parts `qhay6a`, `a49djh`, `y1zihp` and `ngc2a2` do not mention these commands.

Decision for the maintainer: which plan carries it. Both reviews recommend adding it to the `y1zihp` cutover docs patch, because documenting `aw migrate metadata` before the Order 13 cutover would invite users to convert repositories into a format phase-A readers cannot load.

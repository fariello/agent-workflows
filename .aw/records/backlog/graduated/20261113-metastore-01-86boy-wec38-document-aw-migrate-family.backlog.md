---
id: 86boy-wec38
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/86boy-wec38.jsonl; use `aw show 86boy-wec38`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

Document the aw migrate command family for users (carrier for 85quk-mut12 OQ-08 and 69wib-tex39 OQ-05)

## Scope

User documentation (README and reference docs) for `aw migrate`, `aw migrate layout`, bare `aw migrate`, `aw install --migrate`, and `aw migrate metadata` with its `--describe-host`, `--describe-model`, `--describe-limit` and `--no-describe` options. No metastore plan carries it today; `85jeh-ziv46` and its split parts `91cud-qox70`, `95voy-deb78`, `56gov-sed71` and `58weg-ken38` do not mention these commands.

Decision for the maintainer: which plan carries it. Both reviews recommend adding it to the `56gov-sed71` cutover docs patch, because documenting `aw migrate metadata` before the Order 13 cutover would invite users to convert repositories into a format phase-A readers cannot load.

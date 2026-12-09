---
id: 86hiq-cuj23
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/86hiq-cuj23.jsonl; use `aw show 86hiq-cuj23`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed at HEAD c8e713965 (found during IPD 63wuw-yup46). On a legacy-format spec, `aw specs set approved <id6> --by-human --message m` appends `- <day> approved (aw set, --by-human): m`, while `aw specs set <id6> --status approved --by-human --message m` appends `- <day> approved (aw specs, --by-human): m`. The same transition records two different actors depending on the CLI spelling, so history readers that key on the actor see an inconsistent tool name. Reproduce on a tmp git repo with a reviewed spec; compare the appended history lines. Expected: one actor label for both spellings.

## Summary

aw specs set positional spelling writes history actor 'aw set' while the --status spelling writes 'aw specs'

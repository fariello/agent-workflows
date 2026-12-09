---
id: 60sit-pax21
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/60sit-pax21.jsonl; use `aw show 60sit-pax21`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

artifact_meta.read_text silently ignores a prompt's aw-prompt metadata comment when called with the plural record_type 'prompts' (only singular 'prompt' parses it), returning an empty id6/status with no error

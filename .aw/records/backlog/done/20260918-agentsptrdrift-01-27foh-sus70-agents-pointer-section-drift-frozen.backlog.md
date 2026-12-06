---
id: 27foh-sus70
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/27foh-sus70.jsonl; use `aw show 27foh-sus70`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

AGENTS.md#aw:pointer is drift-frozen: its recorded hash no longer matches the on-disk body, so _apply_section_consent treats it as user drift and every install discards the regenerated section, meaning no future generator change to the managed block reaches this repo's AGENTS.md

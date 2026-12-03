---
id: krwl3t
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/krwl3t.jsonl; use `aw show krwl3t`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

AGENTS.md#aw:pointer is drift-frozen: its recorded hash no longer matches the on-disk body, so _apply_section_consent treats it as user drift and every install discards the regenerated section, meaning no future generator change to the managed block reaches this repo's AGENTS.md

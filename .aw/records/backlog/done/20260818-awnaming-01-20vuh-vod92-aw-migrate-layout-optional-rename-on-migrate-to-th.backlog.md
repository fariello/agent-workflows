---
id: 20vuh-vod92
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/20vuh-vod92.jsonl; use `aw show 20vuh-vod92`; agents read .aw/AGENT_QUICKSTART.md -->
OQ-02 (awnaming Set, resolved ask-then-offer). Because the record readers are front-matter-driven, a legacy repo's bare-.md records keep working after migration (permanent dual-read), so renaming them to the uniform .type.md grammar is an optional nicety, not a correctness requirement. Implement: aw migrate-layout leaves existing records bare by default (gentle); when INTERACTIVE, ASK the human whether to also rename migrated records to the grammar; when NON-INTERACTIVE, default OFF with an opt-in --rename-to-grammar flag. Not a release blocker.

## Summary

aw migrate-layout: optional rename-on-migrate to the .type.md grammar

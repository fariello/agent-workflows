---
id: 85roy-may91
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/85roy-may91.jsonl; use `aw show 85roy-may91`; agents read .aw/AGENT_QUICKSTART.md -->
Problem: research status `intake` is opaque - it does not tell a reader "you still need to do this research", and it is OVERLOADED (means both genuinely-unrun AND finished-but-unpromoted; see this session's 20goj-vug83/83bos-map58 sitting as `intake` despite being done+adopted). Decision: rename `intake` -> `todo` ('Status: todo' unambiguously = the reader must act; beats the passive/ambiguous `pending`). New research lifecycle: `todo` -> `active` -> `reference`/`archive`.

Scope: rename the status token across the ~8 modules that reference `intake` (`research_contract.py` STATUSES/HOT_STATUSES, `research_cmd.py` creation default, `research_index.py`, `research_archive.py`, `attention.py` + `attention_contract.py` classification, `cli.py`, `term.py`), migrate existing on-disk docs' frontmatter `status: intake` -> `status: todo`, and update INDEX regeneration. Keep the attention classification behavior (todo research = READY/needs-attention) identical - only the token changes.

Coupling: the rename fixes the NAME; the OVERLOAD (unrun vs done-but-unfiled) is fixed by spec 10naf-vim64 (`research-lifecycle-reliability`, tool-owned state advancement). Ride this rename WITH 10naf-vim64's state-advancement work so `todo` means genuinely-not-started, not done-but-unadvanced. Cross-referenced in 10naf-vim64. Origin: user - "what the hell does 'intake' even mean?"

## Summary

Rename research status 'intake' -> 'todo' (intuitive 'you still need to do this'); migrate the 8 modules + existing docs; ride with 10naf-vim64's state-advancement so 'todo' means genuinely-not-started

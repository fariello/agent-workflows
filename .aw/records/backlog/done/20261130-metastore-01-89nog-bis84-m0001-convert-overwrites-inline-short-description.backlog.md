---
id: 89nog-bis84
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/89nog-bis84.jsonl; use `aw show 89nog-bis84`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during 66zar-wuj71 diagnostic apply in tmp/45mih-hop53-rehearsal: (1) agent_workflows/migrations/m0001_convert.py (around line 1375) unconditionally assigns fields['short_description'] = desc_info['short_description'] when descriptions.jsonl has an entry, overwriting existing inline Short-Description fields on 269 records (including 210 real records in 43vap-cog92's descriptions.jsonl plus YAML-front-matter research report 23paf-ner63). This causes m0001_verify.py step-6 round-trip verification to refuse --apply with 268+ Field 'short_description' mismatch errors. Also m0001_describe.py does not skip records that already carry an inline Short-Description. (2) Passing --no-describe returns before reading descriptions.jsonl (reused=0, leaving 3,418 records undescribed, which step-6 verification refuses on --apply), while omitting --no-describe invokes a model for the 172 records created/modified since 43vap-cog92 ran on 2026-11-26 (86 new, 86 digest-changed), and --describe-limit rejects 0. Fix: preserve existing inline Short-Description fields in m0001_convert.py and skip them in m0001_describe.py, and support cached-only journal reuse (or top up descriptions.jsonl before 45mih-hop53).

## Summary

Stop m0001_convert from overwriting existing inline Short-Description fields with descriptions.jsonl entries and add cached-only journal reuse

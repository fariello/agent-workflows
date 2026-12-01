- Id: xlensb
- Status: done
- Graduated-To: metastore
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Stop m0001_convert from overwriting existing inline Short-Description fields with descriptions.jsonl entries and add cached-only journal reuse
- Short-Description: Stop m0001_convert from overwriting existing inline Short-Description fields with descriptions.jsonl entries and add cached-only journal reuse
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-01 done (aw backlog): closed by aw agy run: IPD wej4v0 executed (every IPD carrier is executed and this run executed .aw/records/plans/executed/20261130-metastore-342-wej4v0-preserve-inline-short-description-in-m0001-and-allow-cached.ipd.md); evidence .aw/records/plans/executed/20261130-metastore-342-wej4v0-preserve-inline-short-description-in-m0001-and-allow-cached.ipd.md
- 2026-12-01 graduated (aw set): Graduated to metastore Order 342 (wej4v0)
- 2026-12-01 created (aw backlog): Stop m0001_convert from overwriting existing inline Short-Description fields with descriptions.jsonl entries and add cached-only journal reuse

Observed during 5qyba0 diagnostic apply in tmp/cxxmyv-rehearsal: (1) agent_workflows/migrations/m0001_convert.py (around line 1375) unconditionally assigns fields['short_description'] = desc_info['short_description'] when descriptions.jsonl has an entry, overwriting existing inline Short-Description fields on 269 records (including 210 real records in tub3ir's descriptions.jsonl plus YAML-front-matter research report 6wh98r). This causes m0001_verify.py step-6 round-trip verification to refuse --apply with 268+ Field 'short_description' mismatch errors. Also m0001_describe.py does not skip records that already carry an inline Short-Description. (2) Passing --no-describe returns before reading descriptions.jsonl (reused=0, leaving 3,418 records undescribed, which step-6 verification refuses on --apply), while omitting --no-describe invokes a model for the 172 records created/modified since tub3ir ran on 2026-11-26 (86 new, 86 digest-changed), and --describe-limit rejects 0. Fix: preserve existing inline Short-Description fields in m0001_convert.py and skip them in m0001_describe.py, and support cached-only journal reuse (or top up descriptions.jsonl before cxxmyv).

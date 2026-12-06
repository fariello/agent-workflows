---
id: 82neq-way81
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/82neq-way81.jsonl; use `aw show 82neq-way81`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Legacy backlog items (including tests/migration_corpus.py mixed_layout qa1z04) serialize work_kind as - Kind: <value>. m0001_convert.py mapped Kind only for specs/plans and omitted it from backlog_map, triggering unknown-field census refusal during mixed_layout migration. Added Kind -> work_kind to backlog_map under 54fem-qug23.

## Summary

m0001_convert.backlog_map omitted legacy Kind field alias for work_kind (fixed in 54fem-qug23)

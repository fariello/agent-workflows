---
id: 78puf-pox35
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/78puf-pox35.jsonl; use `aw show 78puf-pox35`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

fixture_codemod._is_body_or_oq_kwarg misclassifies full record literals passed via body= to non-RecordBuilder helpers (such as _mk_plan in tests/test_attention.py) as body prose (legacy-kept) instead of rewriting or classifying as hand

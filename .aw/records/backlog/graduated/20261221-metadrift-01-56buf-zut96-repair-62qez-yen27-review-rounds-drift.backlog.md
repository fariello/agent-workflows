---
id: 56buf-zut96
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/56buf-zut96.jsonl; use `aw show 56buf-zut96`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

On main before IPD 28sut-fag42 started (HEAD 71dd73afd301), aw check meta exits 1 with two meta.review-rounds-drift findings for executed plan 62qez-yen27. In .aw/records/meta/62qez-yen27.jsonl, review round 2 (seq 14) was logged without review_ref while .aw/records/reviews/20261213-ctrlc-flake-01-62qez-yen27-diagnose-and-fix-the-intermittent-consecutive-ctrl-c-prompt.review.md contains rounds [1, 2]. aw meta repair 62qez-yen27 reports nothing to repair, leaving aw check meta failing on main.

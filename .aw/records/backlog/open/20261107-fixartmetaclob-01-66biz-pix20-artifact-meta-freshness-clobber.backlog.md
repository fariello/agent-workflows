---
id: 66biz-pix20
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/66biz-pix20.jsonl; use `aw show 66biz-pix20`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

artifact_meta cache freshness clobbered projections: a review file, a log's mirror .md, or a git mv's old path deleted the artifact row; deleted review rows lingered; cold build re-scanned the repo per id-less file (about 5 min)

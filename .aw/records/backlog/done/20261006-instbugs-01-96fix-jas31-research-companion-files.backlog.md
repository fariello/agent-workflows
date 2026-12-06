---
id: 96fix-jas31
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/96fix-jas31.jsonl; use `aw show 96fix-jas31`; agents read .aw/AGENT_QUICKSTART.md -->
Observed 2026-10-06 during a fresh target install (research report 65hah-guv89, defect D13, second half): an externally produced report arrived with four CSV companions plus a zip. The research tree has no convention for non-Markdown companions. The workaround was a sibling directory named <report-stem>.data/, which aw research index silently ignores and which set-assign/mv would orphan by renaming the report without it. Wanted: a documented companion convention (for example a directory sharing the doc's id6), recognized by aw research index (listed, and --check flags orphans), and carried along by mv/set-assign/promote/archive. The other half of D13 (an adopt verb that preserves an external body byte-for-byte) is fixed at HEAD by aw adopt (plan 61soy-seh38, Set awinbox); verified 2026-10-06 in a scratch target: the adopted body is a byte-exact suffix of the dropped file. Feature request, recorded rather than planned, per the report's own instruction.

## Summary

Give research documents a companion convention for non-Markdown files (CSV, zip) that index, mv, set-assign, promote and archive carry along

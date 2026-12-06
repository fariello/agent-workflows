---
id: 24bug-tuy54
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/24bug-tuy54.jsonl; use `aw show 24bug-tuy54`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED WHILE AUTHORING PLAN 26kec-mix28. This is the ALREADY-MATERIALIZED casualty of the date-fabrication defect 26kec-mix28 fixes; the code fix prevents the NEXT occurrence and deliberately repairs nothing retroactively.

THE FACTS. `.aw/records/plans/executed/20260101-instsafe-07-26zov-tad66-clean-delta-and-tracking-modes-design-spec.ipd.md` carries `- Date: 2026-07-23 (fleshed 2026-07-26 from research)`. `git log --diff-filter=R --name-status` shows it was renamed from `20260723-1100-07-clean-delta-and-tracking-modes-design-spec.md` in commit `05c4deb1`. So its real date `20260723` WAS present in the old filename, was discarded by the rename, and the `20260101` in its name today is the fabricated constant. Its front-matter `- Date:` is malformed (the trailing parenthetical defeats the anchored date regex), which is why the fabricator fired.

THE WRONG DATE PROPAGATED into prose citations of the plan BY NAME: `DECISIONS.md` cites "IPD 20260101-instsafe-07-26zov-tad66-clean-delta-and-tracking-modes-design-spec", and `.aw/records/specs/deferred/20260726-cleandeltaspec-01-71tox-zes60-clean-delta-and-tracking-modes.spec.md` records it as "produced by IPD `20260101-instsafe-07-26zov-tad66-...`".

WHY THIS IS NOT A SIMPLE git mv, and why it is filed rather than fixed. It is an EXECUTED plan, so AGENTS.md forbids changing what it records and an `ipd-executed-gate` hook enforces that; and the two citations above would have to be rewritten in the same change or become dangling. So the decision is a maintainer call: RENAME with reference rewriting (`aw rename plans` updates name-based references, though note it has the sibling legacy-name bug 26kec-mix28 fixes), or LEAVE it as recorded history and accept that one plan's name lies about its date.

PRIORITY IS LOW AND WORK-KIND IS chore DELIBERATELY: nothing is currently broken by it beyond one record's name being wrong, the real date is recoverable from git, and it is NOT filed as a bug because the live defect is the code path (26kec-mix28) rather than this artifact. It therefore carries no release gate.

## Summary

The executed plan 20260101-instsafe-07-26zov-tad66 carries a fabricated filename date; its real 20260723 survives only in git and the wrong date propagated into DECISIONS.md and a spec

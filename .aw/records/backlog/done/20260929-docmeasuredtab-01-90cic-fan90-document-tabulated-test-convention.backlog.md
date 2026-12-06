---
id: 90cic-fan90
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/90cic-fan90.jsonl; use `aw show 90cic-fan90`; agents read .aw/AGENT_QUICKSTART.md -->
Split out of 54zaq-mov82 while authoring plans 53cex-hoh78 and 36xog-puz67.

The repository has converted many suites to TABLE-DRIVEN form and the convention is real and consistent: a module- or class-level table of tuples shaped (case, <inputs...>, expected, needles, forbidden, why), the case string FIRST as a human-readable prose id, and a trailing 'why' column quoted back in the failure message as 'this row exists because: <why>'. Commit 75b90271 ('test: tabulate eleven more suites (385 -> 160 tests)') states the method in its message: 'clusters differing only in DATA become one table whose rows each carry the rule they encode and which reports every failing row at once. What was a CLASS per mode is now a COLUMN'.

THE CONVENTION IS UNDOCUMENTED. Measured 2026-09-29: 'tabulat', 'table-driven' and 'subtest' appear nowhere in GUIDING_PRINCIPLES.md, CONTRIBUTING.md, AGENTS.md, ARCHITECTURE.md or docs/. It exists purely as a code idiom plus one commit message, so a new author has to infer the row shape by reading tests, and a reviewer has no cited rule to hold a new table to.

WHAT TO WRITE DOWN: the row shape and the case-first rule; the 'why' column and why it is not optional (it is what makes a failing row self-explaining); when tabulating is right (clusters differing only in data) and when it is NOT (the 75b90271 message records that migration tests were deliberately left un-merged, for rollback order, idempotence pairs, consent transcripts, and every assertRaises); and the rule that a row's failure must be raised INSIDE the subTest context or the row's per-row verdict is unobtainable (see 54zaq-mov82 and plan 36xog-puz67).

NOT A DEFECT IN THE TABULATION. This item is documentation of an existing good practice.

## Summary

Document the table-driven (tabulated) test convention: row shape, the why column, and when to tabulate

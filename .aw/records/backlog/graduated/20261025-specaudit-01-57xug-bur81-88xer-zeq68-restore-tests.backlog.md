---
id: 57xug-bur81
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/57xug-bur81.jsonl; use `aw show 57xug-bur81`; agents read .aw/AGENT_QUICKSTART.md -->
Commit 19313eed7 deleted tests/test_standalone_verify.py (28 tests). The audit verb works live at HEAD 5db4791c1 (aw oc run audit: audit-plan-not-found and audit-plan-not-executed refusals; agy redirects with rc 2), but criteria 3, 4, 6, 7, 8 have no test. Also fix: the spec's Implemented-by field points at plans/pending/ (plan 35zuz-baj30 is executed), and the audit prompt advertises a diff_basis value lifecycle-commit (runner_shared.py ~34961) that the spec never defines and the code never produces. The spec is still draft and needs the full walk (to-review, reviewed, approved, implementing, implemented).

## Summary

Restore tests for spec 88xer-zeq68 (standalone executed-plan audit) criteria 3, 4, 6, 7, 8

---
id: 24mus-yud73
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/24mus-yud73.jsonl; use `aw show 24mus-yud73`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during 66zar-wuj71 diagnostic probe running bash .aw/system/cutover/metastore-acceptance-demo.sh tmp/45mih-hop53-rehearsal readonly on the migrated clone (passed 3/8: AC-11, AC-30, AC-36; failed 5/8: AC-1, AC-1b, AC-7, AC-9, AC-41 where AC-41 case 4 is already tracked by backlog 45buw-six18 and AC-7 is tracked separately): (1) AC-1 FAIL (33 surviving hits outside artifact_meta.py and migrations/m0001_*.py): includes live regex agent_workflows/artifact_rename.py:630 (_META_BULLET_LINE_RE) plus docstrings/comments/help strings in ipd_schema.py (12), engine.py (8), artifact_rename.py (4), runner_shared.py (4), agy_runipd.py (1), oc_runipd.py (1), check_engine.py (1), ipd_authoring.py (1), hooks/ipd_dependency_statement_gate.py (1). (2) AC-1b FAIL: 13 of 5,311 scanned records still match legacy bullet detection after migration (including backlog 56men-muh71, prompt 14bih-wof68, and research records 13sex-rej27, 43qiq-sep28, 67taj-nuf93, 30pav-hej62, 19hiw-paz13, 79fim-new77, 38tip-wec53, 85tam-jek98). (3) AC-9 FAIL: 0 INDEX/STATUS files remain in git or on disk, but rg finds 24 INDEX.json/STATUS.md references outside migrations/m0001_*.py across doctor.py, placement_switch.py, layout_migration.py, ipd_lifecycle.py, status_set.py, lane_containment.py, plans_index.py, and completion.py. Reconcile the code patch, m0001 stripping, and 95zux-yon85 exclusion lists so AC-1, AC-1b, and AC-9 pass.

## Summary

Fix post-migration AC-1 (33 hits), AC-1b (13 bullet records), and AC-9 (24 hits) failures in metastore-acceptance-demo.sh readonly

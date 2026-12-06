---
id: 71nab-gip37
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/71nab-gip37.jsonl; use `aw show 71nab-gip37`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

During IPD 53hos-rir27 execution, two direct conflicts were observed between already-executed metastore plans (91hud-fer47, 24nef-poc55) and 53hos-rir27 E-04/D-5/D-6: (1) tests/test_artifact_meta_legacy_writer.py::test_research_yaml_front_matter_field_edit (91hud-fer47) requires op=='set' on research YAML to insert absent keys (priority, short-description), contradicting 53hos-rir27 E-04(c) and V-04(c); (2) tests/test_status_set_meta_writer.py::test_w04_research_without_status_gets_one_before_the_closing_fence (24nef-poc55) requires aw set to insert a missing status: before closing ---, contradicting 53hos-rir27 E-04(d), V-04(d), and E-03(1) (insert after kind:, else before outcome:).

## Summary

Reconcile artifact_meta research YAML legacy writer with 53hos-rir27 D-5 and D-6

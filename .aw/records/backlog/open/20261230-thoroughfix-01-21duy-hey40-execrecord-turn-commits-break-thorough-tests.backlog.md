---
id: 21duy-hey40
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/21duy-hey40.jsonl; use `aw show 21duy-hey40`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during Set testeff7 Order 07 (57vex-wix23) whole-Set make test-all verification on main (base 18f5662f5, HEAD a299463e6): 52 thorough-tier tests across 15 non-testeff7 files fail deterministically after Set execrecord (11dih-koc76, 20yuw-hud44, 49puh-cin85, 41ziz-tup75, 4c5b08625) introduced automatic turn-recording commits (aw: record <phase> turn #N), integration_lock acquisition under turn-recording, and metadata schema v2. Affected files and failure counts: tests/test_runner_verified_split.py (16), tests/test_fix_it_lane_adoption_snapshot.py (10), tests/test_reusable_ipd_runner.py (5), tests/test_review_failure_reason.py (4), tests/test_validate_action.py (3), tests/test_red_ci_stop.py (3), tests/test_lifecycle_policy_full_auto.py (2), tests/test_fixfirst_end_to_end.py (2, MetadataSchemaError schema 1 vs current 2), tests/test_backlog_production.py (1), tests/test_first_review_reconcile_gate.py (1), tests/test_implementing_spec_replan.py (1), tests/test_quick_pipeline_runner.py (1), tests/test_review_sequence_runner.py (1), tests/test_spec_production.py (1), and tests/test_spec_review_dispatch.py (1). Core-tier bare python3 -m pytest passes because these tests run only in the thorough tier.

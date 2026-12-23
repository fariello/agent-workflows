---
id: 87waj-hif80
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/87waj-hif80.jsonl; use `aw show 87waj-hif80`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Commit e0b00564a defaulted fresh aw install repositories to id10 artifact IDs (for example 72bir-coc89), breaking 5 thorough-tier tests that still assert ^[a-z0-9]{6}$ on newly scaffolded plans: tests/test_clean_target_zero_delta_e2e.py::TestCleanTargetZeroDeltaE2E::{test_completely_clean_target_ordinary_use,test_local_only_ordinary_use} and tests/test_work_begin_plan_path_outside_root.py::TestWorkBeginPlanPathOutsideRoot::{test_plan_path_outside_root_completely_clean_target,test_plan_path_outside_root_local_only,test_plan_path_in_root_tracked_records}.

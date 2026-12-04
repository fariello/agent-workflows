---
id: eprbgt
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/eprbgt.jsonl; use `aw show eprbgt`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed on unmodified base commit 071f498ea during z6wodh thorough-suite validation (make test-all): tests/test_check_engine_warnings_perf.py::TestZeroNPlusOneAndConstantResolves::test_path_resolve_counts_stay_constant_from_5_to_50_records fails with AssertionError: artifact_meta.read in scan_once resolves scaled: 21 -> 153. Eliminate the per-record Path.resolve growth inside artifact_meta.read under scan_once so resolve counts stay constant from 5 to 50 records.

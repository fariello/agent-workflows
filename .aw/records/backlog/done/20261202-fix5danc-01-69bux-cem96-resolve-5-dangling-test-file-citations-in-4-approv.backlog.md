---
id: 69bux-cem96
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/69bux-cem96.jsonl; use `aw show 69bux-cem96`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

During the 66zar-wuj71 full-clone metadata cutover rehearsal (run-20261202T185923Z-2748870), tests/test_check_engine_test_citation.py::TestCheckEngineTestCitation::test_live_repository_is_clean failed in post-migration make test-all with 5 check.test-citation-dangling findings across 4 approved specs: (1) .aw/records/specs/approved/20260904-specreview-01-52put-kuc22-cross-type-review.spec.md citing deleted tests/test_run_flag_surface.py; (2) .aw/records/specs/approved/20260912-peractionmodel-01-43hub-hab25-per-action-model-selection.spec.md citing nonexistent tests/test_runner_profiles_e2e.py; (3) .aw/records/specs/approved/20260919-orchconform-01-94van-duw76-orchestrator-conformance-parser-and-repair-loop.spec.md citing nonexistent tests/test_orchestrator_probe.py; and (4) .aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md citing nonexistent tests/test_lane_tool_identity.py and tests/test_runner_item_dependencies.py. Before migration, agent_workflows/check_engine.py::check_spec_test_citations_for_text called artifact_meta.split_history_section(text)[0], which truncated everything below each spec's top-of-file Workflow history heading and hid these 5 citations; once m0001 removes inline Workflow history sections, the full normative bodies are scanned. Fix both the 5 stale citations in those 4 specs (updating each to the real test file or honest retirement/planned wording that does not trigger check.test-citation-dangling) and verify check_spec_test_citations_for_text handles non-trailing Workflow history cleanly on main as well. Acceptance: tests/test_check_engine_test_citation.py passes with 0 failures on both main and a migrated schema-2 clone.

## Summary

Resolve 5 dangling test-file citations in 4 approved specs exposed once m0001 removes top-of-file Workflow history sections

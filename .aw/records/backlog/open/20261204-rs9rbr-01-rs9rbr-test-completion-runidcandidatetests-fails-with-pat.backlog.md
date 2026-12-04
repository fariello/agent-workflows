---
id: rs9rbr
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/rs9rbr.jsonl; use `aw show rs9rbr`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed on unmodified base commit 071f498ea during z6wodh thorough-suite validation (make test-all): tests/test_completion.py::RunIdCandidateTests::test_run_id_candidates_filtering_and_backends fails with agent_workflows.project_context.PathSecurityError because the test fixture configures local_binding.companion_dir at custom_companion inside alt_root, which project_context._validate_companion_dir rejects. Update the test fixture or companion validation contract so the test passes.

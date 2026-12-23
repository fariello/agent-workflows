---
id: 43nac-keq28
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/43nac-keq28.jsonl; use `aw show 43nac-keq28`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

After install auto-registration populates <aw_home>/config/registry.json (commit 9d7ce010f / 70qiz-veg50), rewriting local.json common_dir to a foreign repository in tests/test_record_owner_root.py::test_resolver_rejects_stale_or_foreign_back_pointer causes agent_workflows/project_context.py::record_owner_root to reject Candidate 2 and fall through to Candidate 3 (registry.json), returning target instead of None.

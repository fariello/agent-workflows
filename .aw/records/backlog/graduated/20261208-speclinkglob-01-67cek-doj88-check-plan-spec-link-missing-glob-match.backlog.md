---
id: 67cek-doj88
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/67cek-doj88.jsonl; use `aw show 67cek-doj88`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

In agent_workflows/check_engine.py::check_plan_spec_link_missing, parse_cited_spec_ids extracts cited spec IDs from a pending plan's Scope-Paths, including status-agnostic globs such as .aw/records/specs/**/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md. The exemption loop then checks literal set membership (spec_file in scope_set) against concrete spec paths in spec_files_by_id6. Because a status-agnostic glob does not equal the concrete status-directory path, check_plan_spec_link_missing emits a false-positive advisory INFO finding on plans that already declare the spec edit in Scope-Paths. Match each spec_file against declared Scope-Paths entries using the shared scope-glob matcher instead of literal membership alone.

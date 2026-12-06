---
id: 91tah-zon81
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/91tah-zon81.jsonl; use `aw show 91tah-zon81`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

Proposal from 12puh-nes79: Create and execute a sco

## Agent Proposal from 12puh-nes79

- Run-Id: run-20261121T014040Z-2638602
- Proposing-Item: 12puh-nes79
- Lane-Branch: aw/lane/12puh-nes79
- Blocked-By: test_ac42_this_repository_clone_migration failed with 108 new post-migration attention violations (50 attention.missing-status + 50 attention.history-missing on migrated specs; 8 attention.unknown-status research status 'draft' on research-prompt records) and 8 aw find status mismatches ('-' vs 'draft'); legacy_agents_layout, mixed_layout, and no_sidecar failed on the same two production defects.
- Size: material

### Why
IPD 12puh-nes79 is a test-only verification plan that explicitly excludes modifying production readers ('EXCLUDES: modifying production readers (33reh-nuq85 and its split parts)'). Fixing these two blockers requires (1) updating attention._spec_record / specs validation to validate v2 log-backed specs against artifact_meta.State and artifact_meta.history instead of stripped Markdown bullets (backlog 90yuy-geg86), and (2) resolving the metadata-v2 contract for status-less research-prompt and legacy research records across m0001_convert.py, artifact_meta.py (parse_artifact_mirror two-key grammar), m0001_verify.py, attention.py, cli.py, and the pinned st2.status == 'draft' test in tests/test_m0001_review_conversion.py (backlog 97hup-yov24). Weakening AC-42 assertions would conceal real cutover-blocking regressions before 66zar-wuj71 rehearsal and 45mih-hop53 cutover.

### Proposed Change
Create and execute a scoped fix plan (or graduate backlogs 90yuy-geg86 and 97hup-yov24) to: (1) make agent_workflows/attention.py::_spec_record validate v2 log-backed specs from artifact_meta.State and artifact_meta.history rather than calling legacy specs.validate_spec on stripped Markdown text; and (2) stop m0001_convert.build_record_log from writing invalid status='draft' on status-less research-prompt and legacy research records, aligning artifact_meta mirror parsing, m0001_verify, attention._research_record, cli._find_type_records, and tests/test_m0001_review_conversion.py. After those land, re-run IPD 12puh-nes79 to pass all 6 AC-42 tests and complete E-03/V-03.

### Affected Paths
- agent_workflows/attention.py
- agent_workflows/specs.py
- agent_workflows/migrations/m0001_convert.py
- agent_workflows/artifact_meta.py
- agent_workflows/migrations/m0001_verify.py
- tests/test_m0001_review_conversion.py

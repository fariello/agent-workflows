- Id: 65mw7f
- Status: done
- Close-Evidence: .aw/records/plans/executed/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Reconcile assess IPD templates in metastore-docs.cutover.patch with ipd_authoring.build_skeleton and test_ipd_templates
- Short-Description: Reconcile assess IPD templates in metastore-docs.cutover.patch with ipd_authoring.build_skeleton and test_ipd_templates
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-01 done (aw set): Resolved and verified by executed plan m5z8h9 (Order 330)
- 2026-11-28 blocked (aw set): Fixed by Order 330 (m5z8h9) authored in goesob E-05 (research 6wh98r)
- 2026-11-28 created (aw backlog): Reconcile assess IPD templates in metastore-docs.cutover.patch with ipd_authoring.build_skeleton and test_ipd_templates

Observed during IPD goesob unmarked triage in .aw/state/goesob/scratch (all 4 tests in tests/test_ipd_templates.py):
`.aw/system/cutover/metastore-docs.cutover.patch` updated `.aw/system/workflows/assess/templates/ipd.md` and `orchestrator-ipd.md` with a YAML frontmatter mirror (`---\nid: tmp1d6\nstatus: draft\n---\n<!-- aw-managed: ... -->`) plus an extra `> Manage plan metadata...` callout, whereas `agent_workflows/ipd_authoring.py::build_skeleton` emits body-only markdown starting at `# IPD: ...`. Consequently `TemplateParityTests` fails byte parity and `TemplateLintTests` fails `ipd_lint.lint_text` without log state.

Fix: Reconcile `agent_workflows/ipd_authoring.py::build_skeleton` (and/or the `.aw/system/cutover/metastore-docs.cutover.patch` templates) plus `tests/test_ipd_templates.py` so the child and orchestrator templates match the post-cutover generator contract and pass `tests/test_ipd_templates.py`.

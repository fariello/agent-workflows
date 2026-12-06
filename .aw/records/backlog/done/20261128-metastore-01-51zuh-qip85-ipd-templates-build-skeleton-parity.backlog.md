---
id: 51zuh-qip85
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/51zuh-qip85.jsonl; use `aw show 51zuh-qip85`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during IPD 99yem-pej42 unmarked triage in .aw/state/99yem-pej42/scratch (all 4 tests in tests/test_ipd_templates.py):
`.aw/system/cutover/metastore-docs.cutover.patch` updated `.aw/system/workflows/assess/templates/ipd.md` and `orchestrator-ipd.md` with a YAML frontmatter mirror (`---\nid: tmp1d6\nstatus: draft\n---\n<!-- aw-managed: ... -->`) plus an extra `> Manage plan metadata...` callout, whereas `agent_workflows/ipd_authoring.py::build_skeleton` emits body-only markdown starting at `# IPD: ...`. Consequently `TemplateParityTests` fails byte parity and `TemplateLintTests` fails `ipd_lint.lint_text` without log state.

Fix: Reconcile `agent_workflows/ipd_authoring.py::build_skeleton` (and/or the `.aw/system/cutover/metastore-docs.cutover.patch` templates) plus `tests/test_ipd_templates.py` so the child and orchestrator templates match the post-cutover generator contract and pass `tests/test_ipd_templates.py`.

## Summary

Reconcile assess IPD templates in metastore-docs.cutover.patch with ipd_authoring.build_skeleton and test_ipd_templates

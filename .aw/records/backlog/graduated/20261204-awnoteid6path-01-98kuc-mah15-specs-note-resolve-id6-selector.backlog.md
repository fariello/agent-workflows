---
id: 98kuc-mah15
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/98kuc-mah15.jsonl; use `aw show 98kuc-mah15`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

agent_workflows/specs.py::run_note opens Path(args.path) directly and exits 2 with FileNotFoundError when passed a spec id6 (e.g. 'aw specs note 12com-duv52 --message ...'), whereas aw specs set and aw backlog note resolve id6 and selector tokens through selectors.resolve.

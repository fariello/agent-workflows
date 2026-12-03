---
id: o72vjz
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/o72vjz.jsonl; use `aw show o72vjz`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Spec 4sd62s Section 4.5a (GRADUATION_TARGETS) covers spec graduation targets and five existing specs carry - Graduated-To: while pqsx96 carries - From-Plan:, but REGISTRY['spec'] in agent_workflows/artifact_meta.py omits graduated_to and from_plan. m0001_convert preserves them in ## Graduated-To and ## From-Plan body sections.

## Summary

Add graduated_to and from_plan to REGISTRY['spec'] in artifact_meta

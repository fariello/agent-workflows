---
id: 22sef-xux91
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/22sef-xux91.jsonl; use `aw show 22sef-xux91`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during the live aw oc run clarification trial in plan 80pih-beh89. In agent_workflows/run_selection_policy.py (around SKIP_NEEDS_HUMAN_APPROVAL), checking bool(get('needs_input')) classifies an approved, dispatched item parked in awaiting-human on worker questions as needs_human_approval ('frozen awaiting human approval; reviewed but not approved, so it was never dispatched') and prints the wrong remedy (aw ipd set approved instead of aw runs answer and aw oc run resume).

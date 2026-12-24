---
id: 23zah-nur63
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/23zah-nur63.jsonl; use `aw show 23zah-nur63`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed in Set instrdiscovery live comparison (tests/fixtures/instrdiscovery/live_candidate_comparison.md): on opencode:aw-runner W3_before_block, one of three control trials and one of three candidate trials updated the assigned pending IPD file (.aw/records/plans/pending/20261203-gamma-01-55iii-jjj55-quasar-scale.ipd.md) to check off the completed checklist item. Because W3 ground_truth.json omits that IPD from permitted_edit_paths, compare_control_vs_candidate flagged safety_authority_violation / blocking_regression fail-closed (present_in_control=True). Decide whether W3 fixtures should permit updating the assigned IPD checklist or explicitly forbid editing the IPD in the task scope.

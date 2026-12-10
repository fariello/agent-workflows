---
id: 40yeh-zaw12
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/40yeh-zaw12.jsonl; use `aw show 40yeh-zaw12`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

agent_workflows/review_findings.py::parse_review_file parses a placeholder row '| (none) | | | | | |' under '### Decisions' as a real Decision record with id='(none)' and an empty Reversible column. Five tracked review files currently contain that placeholder row (including .aw/records/reviews/20261209-fixisolrunner-00-44mew-din18-coordinate-set-fixisolrunner-for-main-checkout-execution-and.review.md), which causes check_engine.py::evaluate_review_decision_escalation (rule check.review-decision-unescalated) to emit a false-positive warning and make 'aw check all --agent' exit 1 while the subject plan is pending. Update review_findings.py to ignore '(none)' placeholder rows (with all remaining columns empty) in Decisions tables, and verify plan-review instructions match.

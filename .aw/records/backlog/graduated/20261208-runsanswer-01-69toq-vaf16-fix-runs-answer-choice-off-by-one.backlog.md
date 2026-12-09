---
id: 69toq-vaf16
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/69toq-vaf16.jsonl; use `aw show 69toq-vaf16`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during the live aw oc run clarification trial in plan 80pih-beh89. Both aw runs answer and answers.md display options with 1-based numbering (Option 1, Option 2), and aw runs answer --help documents --choice 1 to select Option 1. In agent_workflows/run_cli.py::_run_answer, choice_flag is passed verbatim to agent_workflows/question_inbox.py::write_group_answer and write_answer, which index opt_labels as 0-based (0 <= choice < len(opt_labels) and opt_labels[choice]). Passing --choice 1 on a two-option question silently recorded Option 2 instead of Option 1 and delivered the wrong human decision to the resumed worker.

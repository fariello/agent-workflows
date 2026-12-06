---
id: 32yug-wuf85
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/32yug-wuf85.jsonl; use `aw show 32yug-wuf85`; agents read .aw/AGENT_QUICKSTART.md -->
check_runaway_escalation (agent_workflows/runner_shared.py ~25365) printed a hardcoded \033[31m...\033[0m warning to stderr without calling should_color, so NO_COLOR, --no-color and piped stderr still received raw ANSI escapes (spec 40guz-bip54 color precedence). Found by the 2026-10-25 spec audit. Fixed in the same change: the message is wrapped in red only when should_color(stream) is true; tests test_runaway_warning_honors_no_color (fails on the old code) and test_runaway_warning_is_red_on_a_color_terminal in tests/test_question_drain.py.

## Summary

Runaway-escalation stderr warning ignores NO_COLOR and non-TTY streams

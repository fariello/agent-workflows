---
id: 96hej-cec40
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/96hej-cec40.jsonl; use `aw show 96hej-cec40`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

aw config set now declares --dir (commit 9d7ce010f / 70qiz-veg50), so cli.main(['config', 'set', 'k', 'v', '--dir', '.']) parses --dir and returns nonzero for unknown key 'k' instead of raising SystemExit from argparse. Update tests/test_options_anywhere.py::TestOptionsAnywhereMissingFlagRefusal::test_config_set_undeclared_flag_refusal to assert undeclared-flag refusal on a genuinely undeclared flag or leaf.

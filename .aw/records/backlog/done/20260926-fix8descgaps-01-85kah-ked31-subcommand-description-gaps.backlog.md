---
id: 85kah-ked31
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/85kah-ked31.jsonl; use `aw show 85kah-ked31`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-09-26 while executing plan 98doy-daw83.

WHAT IS WRONG: `tests/test_cli.py::SubcommandDescriptionTests::test_every_subparser_has_fuller_description` fails on eight subparser description gaps:
- config unset: description not longer than help (71 <= 88)
- conf unset: description not longer than help (71 <= 88)
- upgrade-test list: empty description
- upgrade-test new: empty description
- upgrade-test sandboxes: empty description
- upgrade-test probe: empty description
- upgrade-test env: empty description
- upgrade-test clean: empty description

EVIDENCE:
`python3 -m pytest tests/test_cli.py::SubcommandDescriptionTests::test_every_subparser_has_fuller_description -o addopts=""`
AssertionError: Lists differ: ['config unset: description not longer than help (71 <= 88)', 'conf unset: description not longer than help (71 <= 88)', 'upgrade-test list: empty description', 'upgrade-test new: empty description', 'upgrade-test sandboxes: empty description', 'upgrade-test probe: empty description', 'upgrade-test env: empty description', 'upgrade-test clean: empty description'] != []

## Summary

SubcommandDescriptionTests fails on eight subparser description gaps

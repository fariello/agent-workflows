---
id: 62vuh-maf35
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/62vuh-maf35.jsonl; use `aw show 62vuh-maf35`; agents read .aw/AGENT_QUICKSTART.md -->
Measured at HEAD 2e4e4c671 while authoring plan 35mab-bop49 (backlog 84xug-zov18): `python3 -m pytest -o addopts="" -q tests/test_records_root_accessor.py` fails two tests. (1) `test_home_records_runner_discovery` raises FileNotFoundError opening `.aw/records/plans/pending/20261015-cleantgt-01-45jic-huq42-...ipd.md`: plan 45jic-huq42 has since moved to `executed/`, so the test reads a lifecycle path that no longer exists. (2) `test_home_records_reproduction_prompts_index`: `aw index prompts --dir <target>` on a tracked repo with `records_backend: home` exits 2 with 'records directory records/prompts does not exist; nothing was written.', so the home-backed prompts index regression 45jic-huq42 fixed is red again (or the fixture no longer creates the directory). Determine which and fix.

## Summary

tests/test_records_root_accessor.py has 2 failing tests at HEAD (runner_discovery, prompts_index)

---
id: 44tet-deg91
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/44tet-deg91.jsonl; use `aw show 44tet-deg91`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during `83nun-kon24` core test execution: `tests/test_notify_cli.py::test_listen_lifecycle_and_answering` ran in 3.56s under bare `python3 -m pytest` and 3.59s under `aw suite`. Because the test carries the `core` marker and is absent from `tests/slow_allowlist.txt`, `conftest.py::pytest_terminal_summary` prints an unlisted slow-test warning. Add an allowlist entry in `tests/slow_allowlist.txt` with a justification or reduce the test's runtime below 2s so `SLOW TESTS REPORT` reports 0 unlisted slow tests.

## Summary

tests/test_notify_cli.py::test_listen_lifecycle_and_answering exceeds the 2s core slow-test threshold (~3.6s) and is missing from tests/slow_allowlist.txt

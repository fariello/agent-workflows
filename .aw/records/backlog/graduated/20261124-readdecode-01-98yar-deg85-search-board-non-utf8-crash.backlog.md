---
id: 98yar-deg85
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/98yar-deg85.jsonl; use `aw show 98yar-deg85`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

aw search and aw ipd board crash with UnicodeDecodeError on a non-UTF-8 record file

## Problem

`agent_workflows/cli.py::_run_search` (`aw search`) and `agent_workflows/plans.py::scan` (used by `aw ipd board`) read a record with `read_text(encoding="utf-8")` inside `except OSError:`. `UnicodeDecodeError` is a `ValueError`, so a record file holding non-UTF-8 bytes crashes both commands with an unhandled traceback.

Measured 2026-11-24 during /plan-review of plan 27has-bay80: in the `tests/test_readers_cache_parity.py::_build_corpus_repo` corpus with the plan file overwritten by `b'\xff\xfe\x00\x00unparseable-record'`, `aw search clean --agent` and `aw ipd board` both raised `UnicodeDecodeError`.

## Expected behavior

Both commands report the unreadable record as a diagnostic and keep answering for the readable records, as plan 27has-bay80 does for `aw find`.

## Discovery context

Split out of plan 27has-bay80 (backlog 94hop-mip62), whose scope is `aw find` only.

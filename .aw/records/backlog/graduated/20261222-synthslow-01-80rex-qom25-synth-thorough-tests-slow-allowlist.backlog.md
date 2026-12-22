---
id: 80rex-qom25
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/80rex-qom25.jsonl; use `aw show 80rex-qom25`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Twelve thorough-tier synth tests (ten in tests/test_synth_finalize.py and two in tests/test_synth_e2e.py) exceed the 2s slow-test threshold during targeted and thorough pytest runs and emit unlisted-slow-test warnings. Document their allowlist entries in tests/slow_allowlist.txt or optimize fixture setup below 2s.

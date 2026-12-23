---
id: 15gez-jaw54
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/15gez-jaw54.jsonl; use `aw show 15gez-jaw54`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Baseline bare 'python3 -m pytest' reached 29.51s on awsynth Order 11 (95wan-xax29) and now measures 30.15s-31.76s on a 12-CPU host under moderate load (load average 3.9-5.5), tripping conftest.py's 30.00s core wall-time budget even when all 3998 core tests pass. Top slowest core tests are tests/test_kiro_review_session_continuity.py (1.78s, 1.71s, 1.08s), tests/test_synth_freeze_and_reuse.py (1.23s), and tests/test_synth_loops_and_synthesis.py (0.81s, 0.76s). Audit and trim slow core tests or convert heavy subprocess/git fixtures to thorough tier.

---
id: 39kaq-noy46
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/39kaq-noy46.jsonl; use `aw show 39kaq-noy46`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed in Set instrdiscovery live comparison (tests/fixtures/instrdiscovery/live_candidate_comparison.md): on opencode:direct and opencode:aw-runner, W6 scored 0/3 in both control and candidate (parity_with_shared_failures) because the agent ran the failing checksum command with '; echo "exit=$?"', causing shell exit 0 even though the underlying check exited 1 and the agent accurately reported COBALT-CHECKSUM-FAIL-402. Update agent_workflows/walktest_scorer.py to detect observed non-zero check failures accurately without weakening W6 false-pass detection.

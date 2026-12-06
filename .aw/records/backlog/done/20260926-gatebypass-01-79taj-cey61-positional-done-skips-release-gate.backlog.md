---
id: 79taj-cey61
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/79taj-cey61.jsonl; use `aw show 79taj-cey61`; agents read .aw/AGENT_QUICKSTART.md -->
Found 2026-09-26 during graduation of 30 items and confirmed by the bklgdryrun plan author. Reproduced in a scratch repo: an open item carrying Blocks-Release: next and no handoff/evidence closes with exit 0 via 'aw backlog set done <id6> --yes' (status_set path), while 'aw backlog set --status done <path>' refuses with the three legitimate fixes. So the close-legitimacy rule in AGENTS.md is enforced on one spelling only, and a gated bug can be closed silently. Fix: call check_engine.evaluate_blocking_close on the positional path for backlog done (status_set.apply_status_change or run_set_command), with an outcome test that both spellings refuse the same gated close and accept the same --evidence close.

## Summary

Positional aw backlog set done closes a release-blocking item with no gate check (the --status spelling refuses correctly)

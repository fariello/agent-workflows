---
id: 70xod-wod58
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/70xod-wod58.jsonl; use `aw show 70xod-wod58`; agents read .aw/AGENT_QUICKSTART.md -->
Plans marked `- Attended: required` (for example 43qag-vaz74) are frozen not-run by `aw oc run` / `aw agy run`, and `aw work begin <id6>` only allocates a worktree. To run one the maintainer must cd into the worktree, start an agent and tell it to execute the plan. Measured 2026-10-17 on 43qag-vaz74: every run since the marker was added (four runs across both hosts) recorded attended-session-required with zero attempts. Fix (maintainer ruling 2026-10-17): `aw work begin` opens the interactive session in the worktree with the execute prompt, and both runners at a terminal pause the queue at an attended plan, open that session, and continue when it exits. Unattended runs keep holding the plan. Interim until runner turns can ask questions themselves (Set qchan, 26sek-zah36).

## Summary

Attended plans are skipped by the runners and need four manual steps (work begin, cd, start an agent, prompt it) to run

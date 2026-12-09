---
description: Autonomous repository queue drainer: triages stranded lanes and stale worktrees, reviews specs, graduates open backlog items, reviews and executes pending plans and Sets, runs or triages pending operational prompts and research prompts (when a research roster or participants are configured), audits missed auto-closeouts, coordinates safely with concurrent peers, and writes a per-agent durable running walkthrough log. Invoke as `/drain [scope]` in any agent or `aw drain` via any configured `aw` runner. Never approves or pushes without explicit session authorization.
argument-hint: "[treat them as optional scope filters or session options (such as a Set id, artifact type, agent tag, or research roster); omit to drain all unclaimed actionable work]"
---

<!-- Deprecation notice: `/drain` is deprecated; prefer `/aw drain`. This alias continues to work for now but will eventually be pruned. -->

Read and execute @.aw/system/workflows/drain/drain.md.

If the user provided arguments, treat them as optional scope filters or session options (such as a Set id, artifact type, agent tag, or research roster); omit to drain all unclaimed actionable work: $ARGUMENTS

Treat the referenced file as the controlling instruction and follow it fully.
Reporting: follow `AGENTS.md#aw:reporting` (concise prose; required reports still in full).

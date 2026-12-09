# drain

Autonomous repository queue drainer for `agent-workflows` (`aw`): triages stranded lanes and stale worktrees, reviews specifications, graduates open backlog items, reviews and executes pending plans and Sets, executes or triages pending operational prompts and research prompts (when configured with a roster), audits missed auto-closeouts, coordinates safely with concurrent peers, and records all actions in a per-agent running walkthrough log.

Run `/drain [scope/options]` from inside any agent (or `read and execute .aw/system/workflows/drain/drain.md`), or invoke it directly via any configured `aw` runner with `aw drain` (`aw drain --dry-run`, `aw drain --print-prompt`, `aw drain --host agy`, `aw drain --research-roster <roster>`).

---
id: 50gov-zib19
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/50gov-zib19.jsonl; use `aw show 50gov-zib19`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

Choose the slash-command syntax: /aw-<verb>, /<verb>, or both, never /aw <verb>; research host collisions and completion first, then reverse the unreleased /aw dispatcher decision (33tar-jot15) before 1.3.0

## Problem

aw installs its workflows as slash commands in agent hosts (OpenCode, Claude Code, and others). Research Set `awnamespace` (reconciliation `33tar-jot15`, 2026-08-13) chose one dispatcher command, `/aw <verb> [args...]`, and planned to drop the per-verb commands by default. Commit `19f11bc48` (2026-08-19) implemented the dispatcher on `main`. No release contains it: `v1.2.0-recreated` and `v1.3.0-rc.1` predate that commit.

Maintainer finding (2026-11-07, from daily use): `/aw <verb>` is unwieldy, and he never uses it. Maintainer ruling: the public syntax will be `/aw-<verb>`, `/<verb>`, or both. It will NOT be `/aw <verb>`. Which of the three is not decided.

Current state on `main` (verified 2026-12-08; supersedes the 2026-11-07 counts below):
- `.opencode/commands/` and `.claude/commands/` each install 26 commands: `aw.md` (the dispatcher) plus 25 bare `/<verb>` commands (`plan-review-long` was retired).
- Of those 25 bare commands, 23 carry a deprecation comment pointing to `/aw <verb>`, and 2 (`/askme` and `/plain`) are exempt (`agent_workflows/engine.py::shim_body`).
- `.agents/skills/` installs 64 skill packages (`aw`, the 25 verbs, 31 `assess-*` catalog entries, and 7 `advise-*` persona entries).
- No `/aw-<verb>` command is installed.

Historical note (2026-11-07 snapshot): `.opencode/commands/` and `.claude/commands/` previously listed 28 commands (`aw.md` plus 27 bare verbs) with only `/askme` noted as exempt.

## What to decide

1. Public syntax: `/aw-<verb>`, `/<verb>`, or both. If both, which one is canonical, and whether the other is a permanent alias.
   - RESOLVED 2026-12-08 by the user via /askme: Prefixed `/aw-<verb>` only (replace all 25 bare `/<verb>` commands with `/aw-<verb>` and remove all deprecation notices). No reason was given.
2. What happens to the `/aw` dispatcher: remove it, or keep it as an undocumented compatibility entry.
   - RESOLVED 2026-12-08 by the user via /askme: Remove the `/aw` dispatcher completely (stop generating `.opencode/commands/aw.md`, `.claude/commands/aw.md`, and `.agents/skills/aw/`, prune them on upgrade, and remove `/aw <verb>` references from docs and tests). No reason was given.
3. What happens to the deprecation comments on the 25 bare commands: resolved by item 1 (remove all bare commands and their deprecation comments).
4. Which docs, installer code, managed AGENTS.md text, and tests change: determined during implementation planning from items 1 and 2 (recorded in `DECISIONS.md` D178).

## Research needed before deciding

Market research with users is not available. Use evidence instead:
- Name collisions: for each supported host, list the built-in and common third-party slash commands, and count collisions with the 27 verb names (for example `/review`, `/init`, `/help`). `33tar-jot15` section 5 has per-host findings to re-check.
- Host constraints: whether each host allows `-` in command names, how it sorts and completes commands (does `/aw-` group the commands in the completion list?), and any length limit.
- Typing cost and discoverability: keystrokes per form, and whether typing `/aw-` then completing lists only aw commands.
- How comparable tools name their slash commands.
- Re-read the `33tar-jot15` reasons for rejecting flat commands and state, for each reason, whether it still holds.

Write the evidence as a research record (`aw research new --apply`) and ask the maintainer to choose through `/askme`.

## Done when

- The maintainer has chosen the syntax, and the choice is recorded in `DECISIONS.md` and in this item.
- Installer, commands, docs, and tests match the choice, with test output pasted.
- `33tar-jot15` gets a workflow note that points to the new decision (its adopted dispatcher decision is reversed).
- This lands before 2.0.0 (`60zop-sep21`) ships (originally filed for 1.3.0; gated on release `60zop-sep21` per maintainer instruction on 2026-12-08).

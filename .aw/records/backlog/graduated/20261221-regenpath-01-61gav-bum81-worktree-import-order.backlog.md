---
id: 61gav-bum81
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/61gav-bum81.jsonl; use `aw show 61gav-bum81`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Running python3 tools/regen_agents_block.py inside a linked git worktree places tools/ rather than the worktree root at sys.path[0], so from agent_workflows import engine imports the editable main checkout package and reports AGENTS.md as already up to date when the worktree engine.py changed. Inserting Path(__file__).resolve().parent.parent at sys.path[0] before importing agent_workflows fixes direct script invocation in isolated worktrees. Discovered while executing IPD 26yaj-mek30.

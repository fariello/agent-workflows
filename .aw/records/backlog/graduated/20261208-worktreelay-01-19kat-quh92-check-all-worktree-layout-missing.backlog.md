---
id: 19kat-quh92
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/19kat-quh92.jsonl; use `aw show 19kat-quh92`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during isolated worktree execution of IPD 52kup-rir39: `aw check all` exits 1 with 0 errors and 1 warning (`check.system-layout-missing` on `.aw/system/layout.json`). Because `.aw/system/VERSION` is tracked in git while `.aw/system/layout.json` is gitignored (`.aw/.gitignore:35`), every fresh clone and isolated git worktree lane where `aw install` has not run triggers `check.system-layout-missing` (warning severity, causing exit 1), conflicting with the fresh-clone silent-check design intent documented in `agent_workflows/check_engine.py`.

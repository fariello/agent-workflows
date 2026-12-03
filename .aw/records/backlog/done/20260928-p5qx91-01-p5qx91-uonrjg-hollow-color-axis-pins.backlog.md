---
id: p5qx91
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/p5qx91.jsonl; use `aw show p5qx91`; agents read .aw/AGENT_QUICKSTART.md -->
Approved spec uonrjg references two test pins for the color axis that were deleted in commit 19313eed.

Maintainer ruling (2026-09-28): We test outcomes and functionality, never code structure or text in a script. Zero tests that pin code. Do NOT restore single-originating-definition AST/source pins; any color testing must focus strictly on observable outcomes (e.g. proper styling and ANSI output across terminal and non-terminal environments).

## Summary

Approved spec uonrjg cites two color-axis test pins that commit 19313eed deleted, so the single-originating-definition guarantee is unenforced

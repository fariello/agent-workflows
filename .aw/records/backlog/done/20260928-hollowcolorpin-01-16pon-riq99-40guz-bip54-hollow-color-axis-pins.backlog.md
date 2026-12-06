---
id: 16pon-riq99
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/16pon-riq99.jsonl; use `aw show 16pon-riq99`; agents read .aw/AGENT_QUICKSTART.md -->
Approved spec 40guz-bip54 references two test pins for the color axis that were deleted in commit 19313eed.

Maintainer ruling (2026-09-28): We test outcomes and functionality, never code structure or text in a script. Zero tests that pin code. Do NOT restore single-originating-definition AST/source pins; any color testing must focus strictly on observable outcomes (e.g. proper styling and ANSI output across terminal and non-terminal environments).

## Summary

Approved spec 40guz-bip54 cites two color-axis test pins that commit 19313eed deleted, so the single-originating-definition guarantee is unenforced

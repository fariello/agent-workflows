---
id: 30xop-bot98
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/30xop-bot98.jsonl; use `aw show 30xop-bot98`; agents read .aw/AGENT_QUICKSTART.md -->
tests/deselect_notice.py hardcodes the deselected category names in its runtime notice (the default run skips 'slow' and 'livecorpus'). That string is correct today, so this is not a live staleness bug, but a duplicated-source concern: the notice restates the category list rather than deriving it from pyproject addopts. When a third category is added, the notice silently under-reports. This notice is credited as the runtime mitigation for stale instructions, but tests/test_suite_instruction_marker_parity.py does not cover it (it verifies engine instruction prose). Filed per IPD 63guk-toh70 E-06.

## Summary

Derive deselected category names in tests/deselect_notice.py instead of hardcoding

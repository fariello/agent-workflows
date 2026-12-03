---
id: 24e5zv
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/24e5zv.jsonl; use `aw show 24e5zv`; agents read .aw/AGENT_QUICKSTART.md -->
tests/test_ipd_lint.py CitationAnchorAdvisoryTests.test_the_detector_discriminates_on_the_real_corpus_with_the_gate_disabled asserts citations > 500 across SOURCE_PLANS pending/*.ipd.md. As plans transition to executed, the pending count dropped to 449, failing the test suite.

## Summary

CitationAnchorAdvisoryTests asserts citations > 500 across pending plans, failing as pending corpus shrinks

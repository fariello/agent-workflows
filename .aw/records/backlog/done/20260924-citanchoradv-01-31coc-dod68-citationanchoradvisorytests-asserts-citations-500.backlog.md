---
id: 31coc-dod68
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/31coc-dod68.jsonl; use `aw show 31coc-dod68`; agents read .aw/AGENT_QUICKSTART.md -->
tests/test_ipd_lint.py CitationAnchorAdvisoryTests.test_the_detector_discriminates_on_the_real_corpus_with_the_gate_disabled asserts citations > 500 across SOURCE_PLANS pending/*.ipd.md. As plans transition to executed, the pending count dropped to 449, failing the test suite.

## Summary

CitationAnchorAdvisoryTests asserts citations > 500 across pending plans, failing as pending corpus shrinks

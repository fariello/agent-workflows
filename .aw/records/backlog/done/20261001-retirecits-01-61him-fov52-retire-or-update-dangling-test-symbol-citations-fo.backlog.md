---
id: 61him-fov52
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/61him-fov52.jsonl; use `aw show 61him-fov52`; agents read .aw/AGENT_QUICKSTART.md -->
Several comments in runner_shared.py and agy_runipd.py cite deleted tests that were retired code pins (e.g. tests/test_review_findings_cascade.py::SharedPredicateTests which pinned attribute existence and source text, and tests/test_runner_stop_triggers.py which regexed subcommands out of source). Because these code pins were deleted per GUIDING_PRINCIPLES P16 and cannot return, the citing comments should be updated to remove or retire the dead citations.

## Summary

Retire or update dangling test-symbol citations for code pins in runner_shared and agy_runipd

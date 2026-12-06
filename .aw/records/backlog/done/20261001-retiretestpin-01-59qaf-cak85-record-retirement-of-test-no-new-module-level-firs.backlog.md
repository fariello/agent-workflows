---
id: 59qaf-cak85
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/59qaf-cak85.jsonl; use `aw show 59qaf-cak85`; agents read .aw/AGENT_QUICKSTART.md -->
Commit 80db6750c retired test_no_new_module_level_first_party_import_in_runner_shared as a code pin (P16 violation) from tests/test_orchestrator_probe_cache.py, and commit 19313eed deleted that test file. However, runner_shared.py (7 sites) and ipd_lint.py (1 site) still cite the test as an active guard. The comments should be updated to state that the pin was retired and will not return.

## Summary

Record retirement of test_no_new_module_level_first_party_import_in_runner_shared in runner_shared and ipd_lint comments

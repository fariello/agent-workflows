---
id: 71yur-set87
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/71yur-set87.jsonl; use `aw show 71yur-set87`; agents read .aw/AGENT_QUICKSTART.md -->
Found while authoring plan 10nok-fek70 (backlog 30miz-yez83), measured at HEAD 98e3ea9a.

THE GENERAL PROBLEM. Commit 19313eed ("test: trim test suite from 9,136 to under 2,000 tests") deleted roughly 7,000 tests. Some of those tests were the ONLY guard on a property the repository still relies on and still DOCUMENTS as guarded. Nothing has audited which.

THE MEASURED INSTANCE that prompted this. Backlog 30miz-yez83 pointed at one symbol, `add_output_mode_flags`, and the audit of that single symbol found:

* its per-host `--help` text can be cross-contaminated with a FULL BARE SUITE STILL GREEN (2935 passed, 2 skipped) - and that exact regression already shipped once, in 63b71d8b, filed as backlog 41cen-wam52;
* its lifted body can be RE-INLINED into a host with the full bare suite still green;
* three test files cited as its safety net (test_rununify_build_parser.py, its characterization twin, test_runner_refork_guard.py) are all gone;
* two SHIPPED COMMENTS in oc_runipd.py and agy_runipd.py still cite test_runner_refork_guard.py as a live requirement.

Plan 10nok-fek70 closes those two gaps for that ONE symbol. It is one sample. The deleted test_runner_refork_guard.py alone held a whole REFORK_TABLE of owned symbols, so the same question applies to every row of it.

THE WORK. Systematically diff what the deleted files ASSERTED against what survives: recover the deleted files from git (19313eed^), enumerate the properties each asserted, and for each determine whether a surviving test covers it. Produce a triage list, not necessarily a fix; each real gap becomes its own item. Prefer MUTATION as the test of coverage (the technique that found both gaps above), since a property can look covered by a test that reads its expected value from the same place the code reads it. CRITICAL MAINTAINER DIRECTIVE: We test outcomes and functionality, never code structure or text in a script. Exclude all deleted tests that tried to pin code, AST, or text (e.g. refork tables, source-reading tests, line counts); only genuine behavioral outcomes lacking coverage may be triaged or restored.

FILED chore AND medium: the outcome is unknown until measured, so no user-perceptible defect is claimed yet, but one sample of size one already yielded two live gaps and one shipped regression.

## Summary

audit what properties lost their only guard in the 19313eed suite trim

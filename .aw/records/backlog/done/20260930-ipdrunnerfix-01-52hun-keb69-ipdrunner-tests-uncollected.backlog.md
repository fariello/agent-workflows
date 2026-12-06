---
id: 52hun-keb69
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/52hun-keb69.jsonl; use `aw show 52hun-keb69`; agents read .aw/AGENT_QUICKSTART.md -->
Found while authoring plan 38suy-hoj73 (backlog 51fif-tog19), measured at HEAD 27a80985.

WHAT IS WRONG. `pyproject.toml` sets `testpaths = ["tests"]`, and both `Makefile` targets (`test` and `test-all`) invoke `python3 -m pytest tests/` explicitly, so `tools/ipdrunner/test_runagy.py` is collected by NO standard invocation. Grepping `.github/workflows/*.yml` for `ipdrunner` or `test_runagy` returns nothing, so CI does not reach it either.

MEASURED CONSEQUENCE. Running it directly (`python3 -m pytest tools/ipdrunner/test_runagy.py -o addopts=""`) gives `11 failed, 14 passed`. One of those failures is how backlog 51fif-tog19 was found: `AgyParserAndDiscoveryTests::test_read_deps_and_set` asserts `driver._read_id(text)` (a genuine live consumer of `agy_runipd._read_id` via the `runagy.py` shim's `vars()` copy loop) but dies one line later on `driver._read_status(text)` with `AttributeError: module 'runagy' has no attribute '_read_status'`, because `_read_status` is on NEITHER host. So the file holds the only in-tree evidence for a re-export that nothing else pins, and that evidence has been red and invisible.

THE DECISION THIS NEEDS FROM A HUMAN. Adding `tools/ipdrunner/` to `testpaths` would immediately turn 10 further pre-existing failures red in every developer run and in CI. That is a change to a SHARED gate, so the options are a judgement call: (a) add the path and fix all 11; (b) fix them first, then add the path; (c) decide the shim tests are obsolete and delete the file, accepting that the two shims then have no coverage; (d) leave it uncollected and accept the rot. Plan 38suy-hoj73 deliberately does NOT decide this (it is a low/chore plan) and mitigates only the narrow risk, by pinning its own `_read_id` guarantee inside `tests/` where collection is guaranteed.

FILED chore AND medium: nothing user-visible is broken, but an uncollected test directory is a silent coverage hole that already let one guarantee lapse.

## Summary

tools/ipdrunner/ is outside testpaths, so its tests rot unnoticed (10 failures live there today)

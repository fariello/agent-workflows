---
id: 88bev-jaw66
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/88bev-jaw66.jsonl; use `aw show 88bev-jaw66`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-09-22 at HEAD 2815aa56, from inside a managed worker lane.

WHAT IS WRONG. `conftest.py:78` runs `os.environ.pop("AW_EXECUTION_ROLE", None)` at import time, before collection. `tests/test_worker_role_refusal.py:343` then asserts `os.environ.get("AW_EXECUTION_ROLE") != "worker"` about that same AMBIENT environment. Because the pop always runs first, the assertion can no longer fail for ANY ambient value: it merely confirms the pop. Evidence: `AW_EXECUTION_ROLE=worker python3 -m pytest tests/test_worker_role_refusal.py -o addopts=""` gives `7 passed`, where before the scrub it gave `1 failed, 6 passed`.

WHY IT MATTERS. That test is the guard's OWN test. Its stated purpose is "The DRIVER's own environment must never be worker-marked, or driver_begin would refuse", i.e. it is meant to catch a driver process that is wrongly worker-marked. It can no longer catch that. A safety test that cannot fail is worse than no test, because it reports green.

PROVENANCE, and why this is not a complaint about the scrub. The scrub was added deliberately in `f1a6e94c` ("fix(tests): run the suite in the coordinator role, not as a worker lane", closing 10vut-tuj64 and 38rip-kod58) and it does real good: it is what gives every lane a green bare-suite baseline. Its own comment block even claims "THE GUARD WAS NOT RELAXED ... tests/test_worker_role_refusal.py still passes 7/7", which is true but is exactly the problem: it passes 7/7 because the assertion became unfalsifiable, not because the property still holds.

ALSO MEASURED: the scrub MASKS the underlying test-side defect rather than fixing it. Re-asserting the marking after the scrub (a `pytest_configure` plugin) still reddens 31 tests at 2815aa56, with the same 10/9/8/2/1/1 six-file split 71gom-fer38 recorded. Plan 65ken-jov71 fixed 30 of those by making the tests declare their role, so they now pass with the marking present even if the scrub were removed; this item is the remaining 31st.

THE FIX, which is already designed elsewhere: approved plan 36res-fev61 declares `tests/test_worker_role_refusal.py` and its F-18 is precisely this - assert against a CONSTRUCTED env mapping rather than `os.environ`. 65ken-jov71 deliberately did not touch the file (36res-fev61 owns it and forbids it), which is why this is filed rather than fixed.

GATED because a safety guard that cannot fail is a live defect in shipped test coverage.

## Summary

The root conftest scrub makes the worker-role guard's own test vacuous: test_driver_own_process_is_not_worker_role can no longer fail for any ambient value

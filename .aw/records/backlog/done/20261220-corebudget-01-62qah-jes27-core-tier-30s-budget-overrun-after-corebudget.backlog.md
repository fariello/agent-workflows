---
id: 62qah-jes27
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/62qah-jes27.jsonl; use `aw show 62qah-jes27`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during plan 41cas-tex81 E-01 on commit 936e6a2dd in an isolated git worktree after Set corebudget (orchestrator 71dum-mag86) reached executed and backlog 90kuc-tit99 closed done. Running env -u AW_CORE_BUDGET_ENFORCE python3 -m pytest with AW_CORE_BUDGET_ENFORCE unset passed all 3615 selected core tests (1 skipped, 0 failed) in 44.62s and exited 1 because conftest.py::pytest_sessionfinish enforced the 30.00s budget (Host 1-minute load average: 4.96 on 12 CPUs). The ten slowest recorded core tests each ran in 0.50s to 0.89s (top entry: tests/test_core_smoke.py::test_smoke_host_capabilities_json at 0.89s). Cause unknown: possible factors include cold bytecode cache in a fresh worktree, concurrent host load below the 12-CPU oversubscription threshold, or core tests added after plan 47fes-tid84 measured 3604 core tests in 19.96s to 21.24s. Acceptance criteria: investigate why bare python3 -m pytest exceeded 30.00s under moderate host load in a fresh worktree, establish the cause with measurements, and bring bare env -u AW_CORE_BUDGET_ENFORCE python3 -m pytest back to reliable exit 0 with 0 failed tests without weakening test detection.

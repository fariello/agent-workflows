---
id: 67kox-meq97
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/67kox-meq97.jsonl; use `aw show 67kox-meq97`; agents read .aw/AGENT_QUICKSTART.md -->
The 44-scenario manifest (tools/awphysical/migration-scenarios.json) + ScenarioCatalogTests exist and pass, and the behaviors are covered by the executed acceptance suite, but Order 12 E-06 additionally requires: (1) a machine-readable binding of every scenario 'expected' token (and every legacy_crosswalk 1-25 assertion token) to one or more fully-qualified automated test methods + a named assertion condition; (2) a schema validator that LOADS each named test and rejects missing/stale/duplicate/unbound tokens; (3) a deliberately-bad-binding fixture that MUST fail. The evidence-matrix names tests.test_acceptance_matrix.PhysicalLayoutAcceptanceTests.test_e06 which does not exist. Completing this unblocks the Order-12 (47pav-poy86) terminal transition and lets the controlling spec 20260810-1447-01 advance to implemented (with orchestrator 00 closeout). Bounded test-infra work; no product-code change expected.

## Summary

awphysical Order 12 E-06: bind every acceptance-manifest expected token to a named test method + schema validator that loads each test (blocks Order 12 completion + spec implemented)

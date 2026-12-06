---
id: 48miw-wam59
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/48miw-wam59.jsonl; use `aw show 48miw-wam59`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Plan 80xut-tec30 E-07 requires tests/test_m0001_any_repo.py to assert AC-42 item (4) (aw find, aw attention --format json, and aw show <id6> --history on a migrated record) and item (5) (aw find before/after parity between legacy readers and log readers). However, 80xut-tec30 Scope excludes moving any reader onto artifact_meta, while 83buh-hej55 (Order 142), 73pow-yes18 (Order 27), 44ham-gex85 (Order 28), and 33reh-nuq85 (Order 08) all declare Item-Dependencies: executed:80xut-tec30. Until those reader moves land, aw attention --format json exits 1 (valid: false, attention.missing-status, attention.uninventoried-tree on .aw/records/meta) and aw find still uses legacy plans_index, research_index, and selectors rather than meta/*.jsonl logs. Re-sequence the aw find parity and aw attention --format json AC-42 assertions to run after Order 08 (or split them into a post-33reh-nuq85 verification plan) and resolve 17feh-nus60 before running the full this-repository clone case in pytest.

## Summary

Resolve circular dependency between 80xut-tec30 AC-42(4)-(5) aw find/attention checks and Order 08 reader moves

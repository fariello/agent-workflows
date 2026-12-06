---
id: 86zab-zah89
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/86zab-zah89.jsonl; use `aw show 86zab-zah89`; agents read .aw/AGENT_QUICKSTART.md -->
The positional spelling aw backlog set done <id> routes to status_set.run_set_command rather than backlog.run_set, and does not run check_engine.evaluate_blocking_close. Measured on a scratch repo with a release-gated item carrying Blocks-Release: next and no carrier: aw backlog set done item01 --yes exits 0 and moves the item to done/, whereas aw backlog set item01 --status done exits 1 with three close fixes. Previously noted as decision D1 of executed plan 12mer-tig48 and not filed.

## Summary

aw backlog set done <id> (positional) skips the release-gate close predicate
